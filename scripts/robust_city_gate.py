"""Research-only spatially supported translation and robust, spatial exposure checks."""
import cv2
import numpy as np


def consensus(first, second, valid):
    sift = cv2.SIFT_create(nfeatures=1600, contrastThreshold=.015)
    clahe = cv2.createCLAHE(2.0,(8,8))
    samples = [sift.detectAndCompute(clahe.apply(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)), valid.astype("uint8"))
               for x in [first,second]]
    report = dict(matches=0, inliers=0, cells=0, shift=None, residual=None)
    (keys_a, a), (keys_b, b) = samples
    if a is None or b is None or min(len(a),len(b)) < 2:
        return report
    def matched(x,y):
        out = {}
        for pair in cv2.BFMatcher().knnMatch(x,y,k=2):
            if len(pair)==2 and pair[0].distance < .78 * pair[1].distance:
                out[pair[0].queryIdx] = pair[0].trainIdx
        return out
    forward, reverse = matched(a,b), matched(b,a)
    pairs = [(keys_a[i].pt, keys_b[j].pt) for i,j in forward.items() if reverse.get(j)==i]
    if len(pairs) < 2:
        return report
    xy = np.asarray(pairs)
    offsets = xy[:,1]-xy[:,0]
    report["matches"] = len(pairs)
    # Exhaustive translation consensus. Bound the displacement only after fitting.
    dist = np.linalg.norm(offsets[:,None]-offsets[None,:],axis=-1)
    votes = (dist <= 1.5).sum(1)
    center = np.median(offsets[dist[votes.argmax()] <= 1.5],axis=0)
    err = np.linalg.norm(offsets-center,axis=1)
    accepted = err <= 1.5
    cells = np.floor(xy[accepted,0] / (np.array(valid.shape[::-1])/3)).clip(0,2)
    n_cells = len(np.unique(cells,axis=0))
    residual = float(np.quantile(err[accepted],.8))
    report.update(inliers=int(accepted.sum()),cells=n_cells,residual=residual)
    if (accepted.sum() >= 8 and accepted.mean() >= .50 and n_cells >= 4
            and residual <= 1.25 and np.linalg.norm(center) <= 12):
        report["shift"] = center.tolist()
    return report


def shadow_fit(first, second, valid):
    if valid.sum() < 256 or np.array_equal(first[valid],second[valid]):
        return False
    a,b = first.astype("float32"),second.astype("float32")
    y,x = np.indices(valid.shape)
    train = valid & ((x + 2*y) % 3 != 0)
    check = valid & ~train
    if not check.any() or not train.any():
        return False
    strength = (a*a).sum(2)
    # Estimate the underlying exposure at mid-quantization. Validate on withheld pixels.
    ratio = ((a*(b+.5)).sum(2) / np.maximum(strength,1)).clip(.2,2.5)
    base = train * strength
    w = base
    for _ in range(3):
        den = cv2.GaussianBlur(w,(0,0),2.5)
        gain = cv2.GaussianBlur(ratio*w,(0,0),2.5)/np.maximum(den,1)
        residual = np.abs(ratio-gain)*np.sqrt(strength)
        w = base * np.minimum(1, 1.5/np.maximum(residual,1e-6))
    if np.ptp(gain[check]) < .04 or (den[check] < 8).any():
        return False
    err = np.abs(np.clip(a*gain[:,:,None]-.5,0,255)-b).max(2)
    return bool(np.quantile(err[check],.999)<2 and err[check].max()<4)


def revise(a,b,valid,info,old_reason):
    result = dict(reason=old_reason,shift=info.get("shift_px"),match=None)
    if valid.sum() < 256:
        result["reason"] = old_reason or "insufficient_alignment_evidence"
        return result
    if old_reason in ("unreliable_alignment","insufficient_alignment_evidence"):
        match = consensus(a,b,valid)
        if match["shift"] is None:
            match = edge_consensus(a,b,valid) or match
        result["match"] = match
        if match["shift"] is not None:
            result.update(reason=None,shift=match["shift"])
    if result["reason"] is None and (shadow_fit(a,b,valid) or scalar_exposure_feasible(a,b,valid)):
        result["reason"] = "robust_smooth_exposure"
    return result
def edge_consensus(first, second, valid):
    """Vote on long, stable edges. Reject flat or ambiguous spatial correlations."""
    def edges(image):
        gray = cv2.cvtColor(image,cv2.COLOR_RGB2GRAY).astype(np.float32)
        gray = cv2.GaussianBlur(gray,(0,0),1.2)
        dx = cv2.Sobel(gray,-1,1,0)
        dy = cv2.Sobel(gray,-1,0,1)
        magnitude = cv2.magnitude(dx,dy)
        # Structure tensor directions are invariant to local contrast reversals.
        scale = np.minimum(magnitude, np.quantile(magnitude[valid],.90)) / (magnitude*magnitude+1)
        return np.stack([scale*dx*dx,scale*dy*dy,scale*dx*dy],axis=-1).astype(np.float32)
    a,b=edges(first),edges(second)
    h,w=valid.shape
    votes=[]
    for y in range(8,h-38,32):
        for x in range(8,w-38,32):
            if not valid[y-6:y+38,x-6:x+38].all():
                continue
            patch=a[y:y+32,x:x+32]
            if np.std(patch)<2:
                continue
            score=cv2.matchTemplate(b[y-6:y+38,x-6:x+38],patch,cv2.TM_CCOEFF_NORMED)
            iy,ix=np.unravel_index(score.argmax(),score.shape)
            value=score[iy,ix]
            score[max(0,iy-1):iy+2,max(0,ix-1):ix+2]=-1
            if value>=.45 and value-score.max()>=.04 and 0<ix<12 and 0<iy<12:
                votes.append((ix-6,iy-6,x,y))
    if len(votes)<4:
        return None
    pts=np.array(votes)
    delta=pts[:,:2]
    dist=np.linalg.norm(delta[:,None]-delta[None,:],axis=2)
    ok=dist[(dist<=1.5).sum(1).argmax()]<=1.5
    spread=np.ptp(pts[ok,2:],axis=0)
    if ok.sum()<4 or ok.mean()<.55 or np.min(spread)<64:
        return None
    return dict(shift=np.median(delta[ok],axis=0).tolist(),matches=len(votes),inliers=int(ok.sum()),
                residual=float(np.quantile(np.linalg.norm(delta[ok]-np.median(delta[ok],axis=0),axis=1),.8)),
                method="gradient_patch_consensus")

def scalar_exposure_feasible(first, second, valid):
    """Can each RGB triplet arise from one smooth, spatially varying exposure?

    Integer rendering censors the underlying gain. Test intervals on both axes
    instead of treating quantization noise on dark pixels as a surface change.
    """
    a,b = first.astype(np.float32),second.astype(np.float32)
    if valid.sum()<256 or np.array_equal(a[valid],b[valid]):
        return False
    lower=np.max(np.where(a>0,(b-.01)/np.maximum(a,1),0),axis=2).clip(.25,2)
    upper=np.min(np.where((a>0)&(b<255),(b+1.01)/np.maximum(a,1),np.inf),axis=2).clip(.25,2)
    if np.any((a[valid]==0)&(b[valid]>0)) or np.any(lower[valid]>upper[valid]):
        return False
    # Use a smooth fitted field as the witness. Clipping it into each exact
    # quantization interval must still leave a physically smooth field.
    den=np.sum(a*a,axis=2)*valid
    num=np.sum(a*(b+.5),axis=2)*valid
    smooth=cv2.GaussianBlur(num,(0,0),3)/np.maximum(cv2.GaussianBlur(den,(0,0),3),1)
    witness=np.clip(smooth,lower,upper)
    for axis in (0,1):
        adjacent=np.diff(valid.astype(int),axis=axis)==0
        adjacent &= np.take(valid,np.arange(valid.shape[axis]-1),axis=axis)
        if adjacent.any() and np.max(abs(np.diff(witness,axis=axis))[adjacent])>.025:
            return False
    return np.ptp(witness[valid])>.04
