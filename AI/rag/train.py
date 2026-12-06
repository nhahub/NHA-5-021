"""Fit the retrieval index and source-ranking weights. No tutor questions or answers are read."""
import json
from collections import Counter
import numpy as np
from AI.rag.assets import digest, MODEL
from AI.rag.corpus import collect, terms, GOLD
from AI.rag.networks import Embedder, Reader
from AI.rag.search import Search

# Source-level training labels. Runtime never matches an incoming question against these strings.
TRAIN = {
    "NASA_BVAD_2022": "baseline assumptions used to compare spacecraft life support systems",
    "NASA_ECLSS": "air revitalization carbon dioxide removal on the station",
    "NASA_EXOPLANETS": "planet beyond the Solar System",
    "NASA_EXOPLANET_METHODS": "observational techniques for detecting distant planetary systems",
    "NASA_FALSE_COLOR": "multispectral band assignments in Earth photography",
    "NASA_FISSION_POWER": "fission technology for electrical power on a lunar surface",
    "NASA_HABITABLE_ZONE": "conditions for liquid surface water around a star",
    "NASA_KEPLER": "space telescope extended K2 survey of distant stars",
    "NASA_MOON_FACTS": "natural satellite of Earth and its surface features",
    "NASA_MOON_WEATHER": "lunar environment and temperature extremes",
    "NASA_ORION_CREW": "space capsule crew accommodations for Artemis",
    "NASA_REMOTE_SENSING": "active and passive sensors recording electromagnetic energy remotely",
    "NASA_SATELLITE_INTERPRETATION": "scale shadows and context when interpreting overhead imagery",
    "NASA_TESS": "all sky survey mission for planets orbiting nearby bright stars",
    "NASA_TRANSITS": "alignment of an orbiting body crossing the stellar disk",
    "NASA_USE_POLICY": "permission for using NASA photos and logos",
    "NASA_WATER_RECOVERY_2023": "ISS demonstration of wastewater reclamation",
    "NASA_WATER_TECH_BRIEF": "technical requirements for potable water consumed by crew",
    "W3C_ACCESSIBILITY_INTRO": "making the web usable for people with disabilities",
    "W3C_DOCUMENT_LICENSE": "conditions on redistributing a World Wide Web Consortium publication",
    "W3C_FORMS_LABELS": "accessible names for form input fields",
    "W3C_KEYBOARD": "navigating an interface without a pointing device",
    "W3C_PAGE_STRUCTURE": "semantic regions and headings on a web page",
}

def fit_ranker(search, encoder):
    labels = np.array([search.passages[w["passage"]]["document_id"] for w in search.windows])
    examples = list(TRAIN.items())
    differences = []
    for (document, question), embedding in zip(examples, encoder.encode([q for _, q in examples])):
        features = search.features(question, embedding)
        positive = features[labels == document]
        negative = features[labels != document]
        # Weak passage labels: choose the closest window from the labeled source.
        best = positive[np.argmax(positive[:, 0])]
        hard = negative[np.argsort(negative[:, 0])[-12:]]
        differences.extend(best - hard)
    x = np.array(differences)
    weights = np.array([0.58, 0.15, 0.05, 0.22])
    prior = weights.copy()
    for _ in range(150):
        gradient = -(x / (1 + np.exp(6 * x @ weights))[:, None]).mean(axis=0)
        weights = np.maximum(.01, weights - .15 * (gradient + .2 * (weights - prior)))
        weights /= weights.sum()
    return weights.tolist()

def main():
    MODEL.mkdir(exist_ok=True, parents=True)
    passages, windows = collect()
    encoder = Embedder()
    counts = Counter(word for w in windows for word in terms(w["text"]))
    idf = {k: float(np.log((len(windows) + 1) / (v + 1)) + 1) for k,v in sorted(counts.items())}
    inputs = [passages[w["passage"]]["title"] + ". " + w["text"] for w in windows]
    vectors = encoder.encode(inputs)
    # Fit ranking using the same numerical representation loaded during inference.
    np.save(MODEL / "vectors.npy", vectors.astype(np.float16), allow_pickle=False)
    reader = Reader()
    prompts = ["Write a question that can be answered by the following passage.\n" +
               p["title"] + ". " + " ".join(p["text"].split()[:110]) for p in passages]
    questions = []
    for i in range(0, len(prompts), 6):
        questions.extend(reader.generate(prompts[i:i+6], 28))
    question_vectors = encoder.encode(questions).astype(np.float16)
    np.save(MODEL / "questions.npy", question_vectors, allow_pickle=False)
    search = Search(passages, windows, vectors.astype(np.float16).astype(np.float32), idf, question_vectors.astype(np.float32))
    weights = fit_ranker(search, encoder)
    bundle = {"passages": passages, "windows": windows, "idf": idf, "weights": weights}
    (MODEL / "index.json").write_bytes(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode())
    manifest = {"version": "research-rag-v1", "documents": len({p["document_id"] for p in passages}),
                "passages":len(passages), "windows":len(windows), "ranker_training_queries":len(TRAIN),
                "gold_bundle_sha256":digest(GOLD / "research_assistant/retrieval_bundle.jsonl"),
                "source_generated_questions":len(questions),
                "weights": weights, "files": {n:digest(MODEL/n) for n in ("index.json","vectors.npy","questions.npy")}}
    (MODEL / "manifest.json").write_bytes((json.dumps(manifest, indent=2)+"\n").encode())
    print(json.dumps(manifest))

if __name__ == "__main__":
    main()
