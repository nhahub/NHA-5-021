"""Deterministic, source-grounded lunar space mission simulation and kit evaluator."""
from decimal import Decimal
import math

from AI.studentchatbot.store import MISSION_ELEMENTS

WATER_PROFILES = ("water_brief_reference", "early_planetary_water", "bvad_nominal_iva")
FOOD_PROFILES = ("bvad_nominal_iva", "iss_packaged_food_reference")


class SimulationError(ValueError):
    """Invalid input for an educational mission simulation."""


def _dec(value):
    return Decimal(str(value))


def _num_out(dec_value):
    return float(round(dec_value, 4))


def validate_simulation_payload(payload, store):
    """Validate and normalize mission simulation inputs."""
    if not isinstance(payload, dict):
        raise SimulationError("Send a JSON object for simulation inputs.")
    allowed = {
        "scenario_id",
        "crewmembers",
        "duration_days",
        "water_profile",
        "food_profile",
        "eva_crewmember_hours",
        "reserve_fraction",
        "selected_elements",
        "supplies",
    }
    extra = set(payload) - allowed
    if extra:
        raise SimulationError(f"Unsupported simulation field(s): {', '.join(sorted(extra))}.")

    scenario_id = payload.get("scenario_id", "lunar_base_30d")
    if not isinstance(scenario_id, str) or scenario_id not in store.scenarios_by_id:
        raise SimulationError("Select a valid mission scenario.")
    scenario = store.scenarios_by_id[scenario_id]
    defaults = scenario["default_inputs"]

    crew = payload.get("crewmembers", defaults["crewmembers"])
    if isinstance(crew, bool) or not isinstance(crew, int) or not 1 <= crew <= 12:
        raise SimulationError("Crewmembers must be an integer between 1 and 12.")

    days = payload.get("duration_days", defaults["duration_days"])
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 180:
        raise SimulationError("Duration days must be an integer between 1 and 180.")

    water_profile = payload.get("water_profile", defaults["water_profile"])
    if not isinstance(water_profile, str) or water_profile not in WATER_PROFILES:
        raise SimulationError(
            "water_profile must be one of: " + ", ".join(WATER_PROFILES) + "."
        )

    food_profile = payload.get("food_profile", defaults["food_profile"])
    if not isinstance(food_profile, str) or food_profile not in FOOD_PROFILES:
        raise SimulationError("food_profile must be one of: " + ", ".join(FOOD_PROFILES) + ".")

    eva_hours = payload.get("eva_crewmember_hours", defaults["eva_crewmember_hours"])
    if isinstance(eva_hours, bool) or not isinstance(eva_hours, (int, float)):
        raise SimulationError("eva_crewmember_hours must be a number between 0 and 500.")
    eva_hours = float(eva_hours)
    if not math.isfinite(eva_hours) or not 0.0 <= eva_hours <= 500.0:
        raise SimulationError("eva_crewmember_hours must be between 0 and 500.")

    reserve = payload.get("reserve_fraction", defaults["reserve_fraction"])
    if isinstance(reserve, bool) or not isinstance(reserve, (int, float)):
        raise SimulationError("reserve_fraction must be a number between 0 and 1.")
    reserve = float(reserve)
    if not math.isfinite(reserve) or not 0.0 <= reserve <= 1.0:
        raise SimulationError("reserve_fraction must be between 0 and 1.")

    selected = payload.get("selected_elements")
    if selected is not None:
        if not isinstance(selected, list) or any(not isinstance(item, str) for item in selected):
            raise SimulationError("selected_elements must be a list of element identifiers.")
        unknown = [item for item in selected if item not in store.elements_by_id]
        if unknown:
            raise SimulationError("Unknown mission element(s): " + ", ".join(unknown))
        # Deduplicate while preserving student selection order.
        selected = list(dict.fromkeys(selected))

    supplies = payload.get("supplies", {})
    if not isinstance(supplies, dict) or len(supplies) > len(store.params_by_id):
        raise SimulationError("Send resource quantities keyed by parameter identifier.")
    for key, item in supplies.items():
        if key not in store.params_by_id or not isinstance(item, dict) or set(item) != {"amount", "unit"}:
            raise SimulationError("Each supply requires a known parameter, amount, and unit.")
        amount = item["amount"]
        if type(amount) not in (int, float) or not 0 <= amount <= 1e12:
            raise SimulationError("Supply amounts must be finite and between zero and one trillion.")
        if item["unit"] != store.params_by_id[key]["unit"].split("/")[0]:
            raise SimulationError("The supply unit must match the selected reference.")

    return {
        "supplies": supplies,
        "scenario_id": scenario_id,
        "crewmembers": crew,
        "duration_days": days,
        "water_profile": water_profile,
        "food_profile": food_profile,
        "eva_crewmember_hours": eva_hours,
        "reserve_fraction": reserve,
        "selected_elements": selected,
    }


# Component water rates partition planetary_total_water. Only the total represents a supply.
WATER_COMPONENTS = {"planetary_drinking_water", "planetary_food_rehydration", "planetary_hygiene_water"}


def resource_readiness(lines, inputs, selected, required, store):
    available = inputs.get("supplies", {})
    assessed = []
    owners = {p: eid for eid, el in store.elements_by_id.items() for p in el["parameter_ids"]}
    used = set()
    for line in lines:
        key = line["parameter_id"]
        if key in WATER_COMPONENTS or owners[key] not in required:
            continue
        used.add(key)
        goal = line["total_with_reserve"]
        low, high = (goal["min"], goal["max"]) if isinstance(goal, dict) else (goal, goal)
        amount = available.get(key, {}).get("amount") if owners[key] in selected else 0
        if amount is None:
            state = "unknown"
        elif amount < low:
            state = "shortage"
        elif amount < high:
            state = "depends_on_profile_range"
        else:
            state = "covered"
        assessed.append(dict(parameter_id=key, label=line["label"], unit=line["unit"],
                             baseline=line["baseline_amount"], required_with_reserve=goal,
                             available=amount, packed=owners[key] in selected, state=state,
                             coverage_percent=None if amount is None or high <= 0 else
                             min(100., round(100 * amount / high, 2))))
    if set(available) - used:
        raise SimulationError("A supply does not belong to this scenario and profile.")
    represented = {owners[key] for key in used}
    unknown = sorted(required - represented)
    shortages = [line for line in assessed if line["state"] == "shortage"]
    limiting = min(shortages, key=lambda line: line["coverage_percent"]) if shortages else None
    state = "covered"
    if not required:
        state = "not_applicable"
    elif unknown or any(line["state"] in ("unknown", "depends_on_profile_range") for line in assessed):
        state = "undetermined"
    elif shortages:
        state = "shortage"
    return dict(state=state, resources=assessed, unquantified_elements=unknown,
                limiting_resource=limiting["parameter_id"] if limiting else None)


class MissionSimulator:
    """Runs source-grounded resource arithmetic and checks student mission kit choices."""

    def __init__(self, store):
        self.store = store

    def _compute_line(self, param_id, crew, days, reserve_dec, eva_dec=None):
        p = self.store.params_by_id[param_id]
        if eva_dec is not None:
            factor_dec = eva_dec
            formula_base = f"{_num_out(eva_dec)} * {p['value']}"
        else:
            factor_dec = _dec(crew) * _dec(days)
            formula_base = f"{crew} * {days} * {p['value']}"

        val = p["value"]
        unit_total = p["unit"].split("/")[0]
        if isinstance(val, dict):
            base_min = factor_dec * _dec(val["min"])
            base_max = factor_dec * _dec(val["max"])
            total_min = base_min * (Decimal("1") + reserve_dec)
            total_max = base_max * (Decimal("1") + reserve_dec)
            return {
                "parameter_id": param_id,
                "label": p["label"],
                "profile_id": p["profile_id"],
                "rate": val,
                "rate_unit": p["unit"],
                "formula": (
                    f"{formula_base}"
                    + (f" * (1 + {_num_out(reserve_dec)})" if reserve_dec > 0 else "")
                ),
                "baseline_amount": {"min": _num_out(base_min), "max": _num_out(base_max)},
                "total_with_reserve": {"min": _num_out(total_min), "max": _num_out(total_max)},
                "unit": unit_total,
                "source_document_id": p["source_document_id"],
                "source_locator": p["source_locator"],
                "applicability": p["applicability"],
                "evidence_passage_ids": p.get("evidence_passage_ids", []),
            }

        base = factor_dec * _dec(val)
        total = base * (Decimal("1") + reserve_dec)
        return {
            "parameter_id": param_id,
            "label": p["label"],
            "profile_id": p["profile_id"],
            "rate": val,
            "rate_unit": p["unit"],
            "formula": (
                f"{formula_base}"
                + (f" * (1 + {_num_out(reserve_dec)})" if reserve_dec > 0 else "")
            ),
            "baseline_amount": _num_out(base),
            "total_with_reserve": _num_out(total),
            "unit": unit_total,
            "source_document_id": p["source_document_id"],
            "source_locator": p["source_locator"],
            "applicability": p["applicability"],
            "evidence_passage_ids": p.get("evidence_passage_ids", []),
        }

    def run(self, inputs):
        """Simulate resource calculations and evaluate mission elements selected by the student."""
        scenario = self.store.scenarios_by_id[inputs["scenario_id"]]
        crew = inputs["crewmembers"]
        days = inputs["duration_days"]
        reserve_dec = _dec(inputs["reserve_fraction"])
        eva_dec = _dec(inputs["eva_crewmember_hours"])
        water_profile = inputs["water_profile"]
        food_profile = inputs["food_profile"]

        lines = [
            self._compute_line("iva_oxygen_consumed", crew, days, reserve_dec),
            self._compute_line("iva_carbon_dioxide", crew, days, reserve_dec),
        ]

        if water_profile == "water_brief_reference":
            lines.append(self._compute_line("hydration_minimum", crew, days, reserve_dec))
        elif water_profile == "early_planetary_water":
            lines.append(self._compute_line("planetary_total_water", crew, days, reserve_dec))
            lines.append(self._compute_line("planetary_drinking_water", crew, days, reserve_dec))
            lines.append(
                self._compute_line("planetary_food_rehydration", crew, days, reserve_dec)
            )
            lines.append(self._compute_line("planetary_hygiene_water", crew, days, reserve_dec))
        else:
            lines.append(self._compute_line("iva_potable_water", crew, days, reserve_dec))

        if eva_dec > 0:
            lines.append(
                self._compute_line("eva_hydration_minimum", crew, days, reserve_dec, eva_dec)
            )

        if food_profile == "bvad_nominal_iva":
            lines.append(self._compute_line("iva_food_dry", crew, days, reserve_dec))
            lines.append(self._compute_line("iva_food_energy", crew, days, reserve_dec))
        else:
            lines.append(self._compute_line("iss_packaged_food", crew, days, reserve_dec))

        selected = inputs["selected_elements"]
        if selected is None:
            selected = list(scenario["required_elements"])
            if eva_dec > 0 and "eva_hydration_kit" not in selected:
                selected.append("eva_hydration_kit")

        selected_set = set(selected)
        required_ids = list(scenario["required_elements"])
        if eva_dec > 0 and "eva_hydration_kit" not in required_ids and scenario["scenario_id"] != "observatory_science_brief":
            required_ids = required_ids + ["eva_hydration_kit"]

        missing_required = [eid for eid in required_ids if eid not in selected_set]
        packed_elements = []
        warnings = []
        related_card_ids = list(scenario["learning_card_ids"])

        for eid in selected:
            el = self.store.elements_by_id[eid]
            if el["bring_priority"] == "trap_misconception":
                warnings.append(
                    "Misconception alert: do not assume ISS's 98% water recovery reduces lunar launch water to 2%. "
                    "A lunar scenario needs verified collection hardware, losses, and reserve assumptions (see card 'student_water_recycling')."
                )
            else:
                packed_elements.append(
                    {
                        "element_id": eid,
                        "name": el["name"],
                        "bring_priority": el["bring_priority"],
                        "what_to_bring": el["what_to_bring"],
                        "what_to_use_it_for": el["what_to_use_it_for"],
                        "exclusions": el["exclusions"],
                    }
                )
            for cid in el["card_ids"]:
                if cid not in related_card_ids:
                    related_card_ids.append(cid)

        missing_details = [
            {
                "element_id": eid,
                "name": self.store.elements_by_id[eid]["name"],
                "why_needed": self.store.elements_by_id[eid]["what_to_use_it_for"],
            }
            for eid in missing_required
        ]
        if missing_details:
            warnings.append(
                "Missing essential mission elements: "
                + ", ".join(item["name"] for item in missing_details)
                + "."
            )

        if (
            scenario["scenario_id"] != "observatory_science_brief"
            and "iss_98_water_recycling_shortcut" not in selected_set
        ):
            status = "ready_for_review" if not missing_details else "incomplete_kit"
        elif "iss_98_water_recycling_shortcut" in selected_set:
            status = "misconception_flagged"
        else:
            status = "observatory_brief"

        ev_ids = [pid for line in lines for pid in line["evidence_passage_ids"]]
        for cid in related_card_ids:
            card = self.store.cards_by_id.get(cid)
            if card:
                ev_ids.extend(card.get("evidence_passage_ids", []))

        related_cards = [
            {
                "card_id": cid,
                "question": self.store.cards_by_id[cid]["question"],
                "answer": self.store.cards_by_id[cid]["answer"],
            }
            for cid in related_card_ids
            if cid in self.store.cards_by_id
        ]

        return {
            "model": "student-simulator-v1",
            "scenario_id": scenario["scenario_id"],
            "scenario_title": scenario["title"],
            "environment": scenario["environment"],
            "status": status,
            "inputs": {
                "crewmembers": crew,
                "duration_days": days,
                "water_profile": water_profile,
                "food_profile": food_profile,
                "eva_crewmember_hours": inputs["eva_crewmember_hours"],
                "reserve_fraction": inputs["reserve_fraction"],
                "selected_elements": selected,
            },
            "calculations": lines,
            "readiness": resource_readiness(lines, inputs, selected_set, set(required_ids), self.store),
            "packed_elements": packed_elements,
            "missing_elements": missing_details,
            "warnings": warnings,
            "non_additive_profile_rules": self.store.profiles.get(
                "non_additive_profile_rules", []
            ),
            "unresolved_inputs": self.store.profiles.get("unresolved_inputs", []),
            "learning_cards": related_cards,
            "citations": self.store.resolve_citations(ev_ids, limit=4),
            "limitations": (
                "Reference educational arithmetic only. Excludes launch hardware mass, tanks, "
                "radiation shielding, unmodeled suit losses, and cost; not a certified NASA flight packing list."
            ),
        }

    def checklist_summary(self):
        """Return compact catalog summary of what elements exist and why each is used."""
        return [
            {
                "element_id": el["element_id"],
                "name": el["name"],
                "bring_priority": el["bring_priority"],
                "what_to_bring": el["what_to_bring"],
                "what_to_use_it_for": el["what_to_use_it_for"],
            }
            for el in MISSION_ELEMENTS
        ]
