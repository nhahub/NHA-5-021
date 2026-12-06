"""Load curated student learning cards, glossary, navigation guides, and simulation data."""
import csv
import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MISSION_ELEMENTS = (
    {
        "element_id": "breathable_oxygen",
        "name": "Breathable Oxygen Supply",
        "category": "essential_bring",
        "bring_priority": "required",
        "summary": "Metabolic oxygen needed to sustain crew respiration inside the habitat.",
        "what_to_bring": "Pressurized or cryogenic metabolic oxygen allocation sized per crewmember per day (baseline nominal IVA consumption: 0.895 kg/(crewmember*day)).",
        "what_to_use_it_for": "Continuous cabin breathing atmosphere and metabolic support; not the complete hardware tank or suit EVA oxygen budget.",
        "parameter_ids": ("iva_oxygen_consumed",),
        "card_ids": ("student_life_support", "student_moon_environment"),
        "exclusions": "Excludes tank dry mass, boil-off losses, leakage, and separate EVA suit oxygen.",
    },
    {
        "element_id": "co2_scrubbing_air_control",
        "name": "CO2 Scrubbing & Cabin Air Revitalization",
        "category": "essential_bring",
        "bring_priority": "required",
        "summary": "ECLSS air-revitalization hardware and CO2 removal capacity for exhaled cabin air.",
        "what_to_bring": "Carbon dioxide removal and atmosphere-control capability matching crew CO2 output (1.085 kg/(crewmember*day) CO2 produced).",
        "what_to_use_it_for": "Removing toxic exhaled carbon dioxide, monitoring pressure, and keeping cabin air breathable across the stay.",
        "parameter_ids": ("iva_carbon_dioxide",),
        "card_ids": ("student_life_support", "student_moon_environment"),
        "exclusions": "Human metabolic CO2 rate is sourced; specific scrubber canister mass and hardware spares remain unresolved.",
    },
    {
        "element_id": "drinking_rehydration_water",
        "name": "Crew Drinking, Rehydration & Habitat Water",
        "category": "essential_bring",
        "bring_priority": "required",
        "summary": "Potable water supply for hydration, food rehydration, and optional hygiene.",
        "what_to_bring": "Water allocation under one explicitly chosen reference profile (e.g., 2.5 L/(crew*day) hydration minimum OR 4.48 kg/(crew*day) early planetary total including hygiene).",
        "what_to_use_it_for": "Drinking hydration, rehydrating freeze-dried meals, and baseline crew hygiene; never add overlapping water profiles together.",
        "parameter_ids": (
            "hydration_minimum",
            "planetary_total_water",
            "planetary_drinking_water",
            "planetary_food_rehydration",
            "planetary_hygiene_water",
            "iva_potable_water",
            "iva_water_in_food",
        ),
        "card_ids": ("student_life_support", "student_water_recycling"),
        "exclusions": "Do not add water_brief_reference, early_planetary_water, and bvad_nominal_iva together; storage tanks and system losses are separate.",
    },
    {
        "element_id": "crew_food_rations",
        "name": "Crew Food Rations",
        "category": "essential_bring",
        "bring_priority": "required",
        "summary": "Daily caloric and nutritional supply measured under a single consistent food profile.",
        "what_to_bring": "Either dry food solids (0.8 kg/(crew*day) providing 12.778 MJ/(crew*day)) OR packaged ISS-style food (1.83-2.39 kg/(crew*day)).",
        "what_to_use_it_for": "Daily metabolic energy and nutrition; choose dry-solids or packaged-mass basis without double-counting both.",
        "parameter_ids": ("iva_food_dry", "iva_food_energy", "iss_packaged_food"),
        "card_ids": ("student_life_support",),
        "exclusions": "Do not sum dry food solids and packaged food; galley hardware and secondary rack mass are excluded.",
    },
    {
        "element_id": "pressurized_lunar_habitat",
        "name": "Pressurized Habitat & Environmental Protection",
        "category": "mission_hardware",
        "bring_priority": "required",
        "summary": "Sealed habitat structure and shielding to protect astronauts from vacuum and lunar hazards.",
        "what_to_bring": "Controlled pressurized enclosure, thermal protection, and surface hazard/radiation planning before deployment.",
        "what_to_use_it_for": "Maintaining breathable pressure, shielding crew against vacuum and thermal extremes where the Moon's thin exosphere cannot support life.",
        "parameter_ids": (),
        "card_ids": ("student_moon_environment", "student_life_support"),
        "exclusions": "Total habitat structural mass and safe radiation stay duration (radiation_safe_stay_days) remain unresolved without site/shielding analysis.",
    },
    {
        "element_id": "eva_hydration_kit",
        "name": "EVA Hydration Allocation (Moonwalk Suit Drink Bag)",
        "category": "mission_hardware",
        "bring_priority": "recommended_for_eva",
        "summary": "Supplemental drinking water allocated strictly for extravehicular hours outside the habitat.",
        "what_to_bring": "Additional 0.24 L per crewmember per EVA hour (e.g., 2 crewmembers x 6 hours = 2.88 L).",
        "what_to_use_it_for": "Keeping astronauts hydrated during suited surface excursions.",
        "parameter_ids": ("eva_hydration_minimum",),
        "card_ids": ("student_moon_environment", "student_life_support"),
        "exclusions": "Hydration only; excludes spacesuit cooling loop water, EVA oxygen, and suit-system losses.",
    },
    {
        "element_id": "surface_power_budget_plan",
        "name": "Surface Power Concept & Load Schedule",
        "category": "mission_hardware",
        "bring_priority": "conditional",
        "summary": "Electrical power capacity reference requiring an explicit habitat equipment load schedule.",
        "what_to_bring": "Energy plan pairing equipment kW loads and operating hours; NASA's fission surface power design target is 40 kW concept capacity.",
        "what_to_use_it_for": "Planning power supply for life support, thermal control, and instruments once actual kW demand is specified.",
        "parameter_ids": ("fission_design_target",),
        "card_ids": ("student_life_support", "student_moon_environment"),
        "exclusions": "40 kW is a technology design target, not measured habitat demand (habitat_power_load_kW remains null).",
    },
    {
        "element_id": "iss_98_water_recycling_shortcut",
        "name": "Unverified 98% Water-Recycling Shortcut (Trap)",
        "category": "misconception_guard",
        "bring_priority": "trap_misconception",
        "summary": "Common misconception: cutting lunar launch water to 2% by assuming ISS's 98% demonstrated recovery applies automatically.",
        "what_to_bring": "Do NOT rely on a 0.98 recovery fraction in place of full lunar water + collection hardware and contingency reserves.",
        "what_to_use_it_for": "Demonstrates why ISS ECLSS/BPA milestones cannot be copied blindly onto a lunar base without equipment, losses, and starting-inventory proof.",
        "parameter_ids": ("iss_water_recovery",),
        "card_ids": ("student_water_recycling", "student_life_support"),
        "exclusions": "lunar_water_recovery_fraction is null; ISS demonstration is system-specific.",
    },
)

MISSION_SCENARIOS = (
    {
        "scenario_id": "lunar_base_30d",
        "title": "Lunar Outpost Simulation (4 Crew · 30 Days)",
        "environment": "Lunar surface habitat (thin non-breathable exosphere, extreme thermal swings)",
        "brief": (
            "Step into an educational 30-day lunar habitat simulation for 4 astronauts. "
            "Select the essential life-support and protection elements to bring, review what each is used for, "
            "compute baseline consumables from NASA sources, and inspect which engineering inputs stay unresolved."
        ),
        "default_inputs": {
            "crewmembers": 4,
            "duration_days": 30,
            "water_profile": "water_brief_reference",
            "food_profile": "bvad_nominal_iva",
            "eva_crewmember_hours": 12.0,
            "reserve_fraction": 0.0,
        },
        "required_elements": [
            "breathable_oxygen",
            "co2_scrubbing_air_control",
            "drinking_rehydration_water",
            "crew_food_rations",
            "pressurized_lunar_habitat",
        ],
        "recommended_elements": ["eva_hydration_kit", "surface_power_budget_plan"],
        "learning_card_ids": [
            "student_moon_environment",
            "student_life_support",
            "student_water_recycling",
        ],
    },
    {
        "scenario_id": "lunar_eva_excursion",
        "title": "Lunar EVA Sortie Prep (2 Crew · 6 Hours)",
        "environment": "Extravehicular lunar traverse outside the protected base",
        "brief": (
            "Prepare a two-astronaut, 6-hour Moonwalk (12 EVA crewmember-hours) anchored to an operational habitat. "
            "Verify what elements support safe suit hydration and habitat airlock return, and recognize which EVA suit figures are excluded."
        ),
        "default_inputs": {
            "crewmembers": 2,
            "duration_days": 1,
            "water_profile": "water_brief_reference",
            "food_profile": "bvad_nominal_iva",
            "eva_crewmember_hours": 12.0,
            "reserve_fraction": 0.0,
        },
        "required_elements": [
            "eva_hydration_kit",
            "breathable_oxygen",
            "co2_scrubbing_air_control",
            "pressurized_lunar_habitat",
        ],
        "recommended_elements": ["drinking_rehydration_water"],
        "learning_card_ids": [
            "student_moon_environment",
            "student_life_support",
        ],
    },
    {
        "scenario_id": "observatory_science_brief",
        "title": "Space Science & Observation Readiness",
        "environment": "Exoplanet transit lab & Earth satellite change observation workflow",
        "brief": (
            "Review core astronomy and Earth-observation concepts from the NVIP learning cards before inspecting "
            "transit dips, false-color bands, and satellite comparison pairs."
        ),
        "default_inputs": {
            "crewmembers": 4,
            "duration_days": 30,
            "water_profile": "water_brief_reference",
            "food_profile": "bvad_nominal_iva",
            "eva_crewmember_hours": 0.0,
            "reserve_fraction": 0.0,
        },
        "required_elements": [],
        "recommended_elements": [],
        "learning_card_ids": [
            "student_transit",
            "student_light_curve",
            "student_kepler",
            "student_tess",
            "student_habitable_zone",
            "student_satellite_context",
            "student_false_color",
        ],
    },
)


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _read_csv(path):
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class StudentKnowledgeStore:
    """In-memory grounded store of student learning cards, guides, glossary, and simulation assets."""

    def __init__(self, bundle_dir=None):
        root = Path(bundle_dir) if bundle_dir else ROOT / "AI/data"
        student, simulator = root / "student", root / "simulation"
        for name, expected in _read_json(root / "manifest.json").items():
            if sha256((root / name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Student bundle checksum mismatch: {name}")
        self.cards = _read_jsonl(student / "knowledge_cards.jsonl")
        self.navigation_guides = _read_jsonl(student / "navigation_guides.jsonl")
        self.glossary = _read_csv(student / "glossary.csv")
        self.parameters = _read_jsonl(simulator / "parameters.jsonl")
        self.profiles = _read_json(simulator / "profiles.json")
        self.worked_examples = _read_jsonl(simulator / "worked_examples.jsonl")
        self.passages_by_id = {}
        for passage in _read_jsonl(student / "evidence.jsonl"):
            if sha256(passage["text"].encode()).hexdigest() != passage["text_sha256"]:
                raise ValueError("Student evidence checksum mismatch")
            self.passages_by_id[passage["passage_id"]] = passage
        for records, key in ((self.cards, "card_id"), (self.parameters, "parameter_id"),
                             (self.navigation_guides, "guide_id")):
            if len(set(r[key] for r in records)) != len(records):
                raise ValueError(f"Duplicate {key} in student bundle")
            for record in records:
                if not set(record["evidence_passage_ids"]) <= self.passages_by_id.keys():
                    raise ValueError(f"Missing citation for {record[key]}")
        self.cards_by_id = {card["card_id"]: card for card in self.cards}
        self.guides_by_id = {guide["guide_id"]: guide for guide in self.navigation_guides}
        self.params_by_id = {param["parameter_id"]: param for param in self.parameters}
        self.elements_by_id = {el["element_id"]: el for el in MISSION_ELEMENTS}
        self.scenarios_by_id = {sc["scenario_id"]: sc for sc in MISSION_SCENARIOS}

    def resolve_citations(self, passage_ids, limit=3):
        """Resolve passage IDs into safe UI citation entries with required notices."""
        citations = []
        seen = set()
        for pid in passage_ids or ():
            if pid in seen:
                continue
            passage = self.passages_by_id.get(pid)
            if not passage:
                continue
            seen.add(pid)
            text = passage.get("text", "").strip()
            quote = text if len(text) <= 420 else text[:417].rsplit(" ", 1)[0] + "..."
            citations.append(
                {
                    "passage_id": pid,
                    "document_id": passage.get("document_id", ""),
                    "title": passage.get("title", ""),
                    "institution": passage.get("institution", ""),
                    "locator": passage.get("locator", ""),
                    "source_url": passage.get("source_url") or passage.get("citation_url") or "",
                    "license_url": passage.get("license_url") or "",
                    "required_notice": passage.get("required_notice")
                    or passage.get("attribution")
                    or "",
                    "quote": quote,
                }
            )
            if len(citations) >= limit:
                break
        return citations

    def overview_payload(self):
        """Serialize student cards, glossary, navigation guides, elements, and simulation scenarios."""
        cards_out = [
            {
                "card_id": c["card_id"],
                "lesson_id": c["lesson_id"],
                "question": c["question"],
                "answer": c["answer"],
                "level": c.get("level", "introductory"),
                "source_document_id": c.get("source_document_id", ""),
                "entry_terms": [t["term"] for t in c.get("entry_terms", [])],
                "citations": self.resolve_citations(c.get("evidence_passage_ids", []), limit=2),
            }
            for c in self.cards
        ]
        guides_out = [
            {
                "guide_id": g["guide_id"],
                "title": g["title"],
                "availability": g.get("availability", ""),
                "steps": g.get("steps", []),
            }
            for g in self.navigation_guides
        ]
        glossary_out = [
            {
                "term": row["term"],
                "cards": [c for c in row.get("cards", "").split(";") if c],
                "source_documents": [d for d in row.get("source_documents", "").split(";") if d],
                "occurrences": int(row.get("occurrences_in_evidence") or 0),
            }
            for row in self.glossary
        ]
        elements_out = []
        for el in MISSION_ELEMENTS:
            element_params = [
                {
                    "parameter_id": pid,
                    "label": self.params_by_id[pid]["label"],
                    "value": self.params_by_id[pid]["value"],
                    "unit": self.params_by_id[pid]["unit"],
                    "profile_id": self.params_by_id[pid]["profile_id"],
                    "source_document_id": self.params_by_id[pid]["source_document_id"],
                    "source_locator": self.params_by_id[pid]["source_locator"],
                }
                for pid in el["parameter_ids"]
                if pid in self.params_by_id
            ]
            ev_ids = [
                pid
                for p in el["parameter_ids"]
                if p in self.params_by_id
                for pid in self.params_by_id[p].get("evidence_passage_ids", [])
            ]
            if not ev_ids:
                for cid in el["card_ids"]:
                    if cid in self.cards_by_id:
                        ev_ids.extend(self.cards_by_id[cid].get("evidence_passage_ids", []))
            elements_out.append(
                {
                    **el,
                    "parameters": element_params,
                    "citations": self.resolve_citations(ev_ids, limit=2),
                }
            )
        return {
            "scope": "student_cards_and_simulation",
            "cards": cards_out,
            "navigation_guides": guides_out,
            "glossary": glossary_out,
            "scenarios": list(MISSION_SCENARIOS),
            "elements": elements_out,
            "profiles": self.profiles.get("profiles", []),
            "non_additive_profile_rules": self.profiles.get("non_additive_profile_rules", []),
            "unresolved_inputs": self.profiles.get("unresolved_inputs", []),
            "worked_examples": self.worked_examples,
        }
