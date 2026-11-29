"""Small paired-image segmentation model and evaluation contracts.

Optional training module: importing the existing viewer never imports PyTorch.
All model outputs remain experimental transition predictions.
"""
from .input_contracts import paired_rgb_input
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


def paired_input(before, after, valid):
    return paired_rgb_input(before, after, valid)


def paired_augmentation(before, after, labels, valid, rotation, flip):
    result = []
    for array in (before, after, labels, valid):
        transformed = np.rot90(array, rotation, axes=(0, 1))
        if flip:
            transformed = np.flip(transformed, axis=1)
        result.append(np.ascontiguousarray(transformed))
    return tuple(result)


def class_weights(counts):
    counts = np.asarray(counts, dtype=np.float64)
    if counts.shape != (10,) or np.any(counts <= 0):
        raise ValueError("Training data must contain all ten classes")
    frequencies = counts / counts.sum()
    # Moderate weights: do not make rare errors overwhelm unchanged pixels.
    values = np.clip(np.sqrt(np.median(frequencies) / frequencies), 0.25, 4)
    return values.astype(np.float32)


def confusion_metrics(matrix):
    cm = np.asarray(matrix, dtype=np.float64)
    tp = np.diag(cm)
    union = cm.sum(0) + cm.sum(1) - tp
    iou = np.divide(tp, union, out=np.full(10, np.nan), where=union > 0)
    true_change = cm[1:, 1:].sum()
    fp, fn = cm[0, 1:].sum(), cm[1:, 0].sum()
    def ratio(n, d):
        return float(n / d) if d else None
    return {"macro_iou": float(np.nanmean(iou)),
            "per_class_iou": [float(v) if np.isfinite(v) else None for v in iou],
            "binary_change_iou": ratio(true_change, true_change + fp + fn),
            "binary_change_precision": ratio(true_change, true_change + fp),
            "binary_change_recall": ratio(true_change, true_change + fn),
            "pixel_accuracy": ratio(tp.sum(), cm.sum()),
            "confusion_matrix": cm.tolist(), "evaluated_pixels": int(cm.sum())}


class ConvBlock(nn.Sequential):
    def __init__(self, inputs, outputs):
        super().__init__(nn.Conv2d(inputs, outputs, 3, padding=1, bias=False),
                         nn.GroupNorm(4, outputs), nn.SiLU(inplace=True),
                         nn.Conv2d(outputs, outputs, 3, padding=1, bias=False),
                         nn.GroupNorm(4, outputs), nn.SiLU(inplace=True))


class SmallChangeUNet(nn.Module):
    """Early fusion U-Net: ordered A, B and signed B-A channels."""
    def __init__(self, width=16, input_channels=9, num_classes=10):
        super().__init__()
        self.enc1 = ConvBlock(input_channels, width)
        self.enc2 = ConvBlock(width, width * 2)
        self.enc3 = ConvBlock(width * 2, width * 4)
        self.bridge = ConvBlock(width * 4, width * 8)
        self.dec3 = ConvBlock(width * 12, width * 4)
        self.dec2 = ConvBlock(width * 6, width * 2)
        self.dec1 = ConvBlock(width * 3, width)
        self.output = nn.Conv2d(width, num_classes, 1)

    def forward(self, x):
        a = self.enc1(x)
        b = self.enc2(F.max_pool2d(a, 2))
        c = self.enc3(F.max_pool2d(b, 2))
        d = self.bridge(F.max_pool2d(c, 2))
        def up(tensor, skip):
            return torch.cat((F.interpolate(tensor, size=skip.shape[-2:],
                                           mode="bilinear", align_corners=False), skip), 1)
        d = self.dec3(up(d, c))
        d = self.dec2(up(d, b))
        return self.output(self.dec1(up(d, a)))


def masked_loss(logits, target, weights):
    valid = target != 255
    if not torch.any(valid):
        raise ValueError("A training batch must contain valid labelled pixels")
    cross_entropy = F.cross_entropy(logits, target, weight=weights, ignore_index=255)
    # Binary Dice encourages the model to retain sparse changed areas.
    changed = 1 - logits.softmax(dim=1)[:, 0]
    truth = ((target > 0) & valid).float()
    predicted = changed * valid
    dice = (2 * (predicted * truth).sum() + 1) / (predicted.sum() + truth.sum() + 1)
    return cross_entropy + 0.25 * (1 - dice)
