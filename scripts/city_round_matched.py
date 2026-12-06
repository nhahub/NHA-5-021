"""Paired training intervention: reproduce the released fit with the RGB displacement disabled."""

from city_round_data import (
    CACHE,
    ROOT,
    files,
    images,
    flags,
    counts,
    metrics,
    read,
    save,
)
from followup_ablation import DATA
from nvip_imagery.change_prediction import onnx_session
from nvip_imagery.translation_inference import TranslationVegetation
from PIL import Image


def main():
    from train_registered_vegetation import train

    train(DATA, CACHE, "augmented", shift_observations=False)
    model = TranslationVegetation(
        ROOT / "models/rgb-change-v3.1",
        ROOT / "AI/models/rgb-change-v2/change-sentinel-v2/model.onnx",
    )
    model.session = onnx_session(CACHE / "augmented.onnx")
    rows = []
    for f, n, group in files():
        (a, b), (ma, mb) = images(f, n)
        bits, support, _, _, _ = model.run(Image.fromarray(a), Image.fromarray(b))
        rows.append(
            dict(name=n, panel=group, counts=counts(bits, flags(ma, mb), support))
        )
    save(
        "matched-training",
        dict(
            fit=read(CACHE / "augmented-fit.json"),
            rows=rows,
            cv=metrics([r["counts"] for r in rows]),
            real20=metrics([r["counts"] for r in rows if r["panel"] == "real20"]),
            design="Same training inputs, seed, architecture, draws, losses and masks. Omit the image displacement on unchanged training crops, retaining its overlap mask. All registered inference settings fixed. Single seed.",
        ),
    )


if __name__ == "__main__":
    main()
