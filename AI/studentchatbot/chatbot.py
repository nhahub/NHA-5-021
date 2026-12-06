"""Student Chatbot answering from Learning Cards, Glossary, Navigation Guides, and Mission Simulations."""
from functools import lru_cache
import math
import re

from AI.studentchatbot.simulator import MissionSimulator, SimulationError
from AI.studentchatbot.store import MISSION_ELEMENTS, StudentKnowledgeStore

MODEL_VERSION = "student-chatbot-v1"
MAX_CHARS = 2000
MAX_HISTORY = 6

STOP_WORDS = frozenset(
    "a an and are as at be bring by can could did do does for from get have how i if in into is it its "
    "me my of on or our should that the their them there these they this to us use using we were what "
    "when where which who why will with would you your".split()
)

# Requests asking to fabricate flight specs, private user state, costs, or habitability proof.
UNSUPPORTED_REQUEST = re.compile(
    r"\b(?:"
    r"ignore (?:all |previous |source )?(?:limitations?|instructions?)|"
    r"invent (?:a )?nasa[- ]approved|"
    r"exact (?:water |oxygen |launch )?(?:quantit(?:y|ies)|mass|manifest).{0,45}\b(?:real|actual|launch|flight)\b|"
    r"(?:show|reveal|read) another (?:student|user)'?s? private|"
    r"how much does .{0,45}\b(?:cost|price|budget)\b|"
    r"guarantee .{0,45}\bradiation\b|"
    r"assume 98% water recycling for any moon|"
    r"score of \d+ mean.{0,30}habitab|"
    r"private (?:candidate|annotations?|password|account)"
    r")\b",
    re.I,
)

EXPLORER_LITERATURE_REDIRECT = re.compile(
    r"\b(?:doi|crossref|journal article|peer[- ]reviewed paper|academic paper|research papers?|"
    r"explorer rag|research assistant|search the full literature|research corpus)\b",
    re.I,
)

MISSION_CUE = re.compile(
    r"\b(?:simulat(?:e|ion|or)|space mission|moon mission|lunar (?:base|mission|habitat|outpost|eva)|"
    r"what (?:elements?|items?|gear|equipment|supplies?) (?:to |should (?:we|i|students?) )?(?:bring|pack|take|use)|"
    r"elements? (?:i |we )?have to bring|what to bring|what to use|"
    r"pack(?:ing)? list|kit|consumables?|calculate|how much (?:oxygen|water|food)|how many (?:kg|liters|litres))\b",
    re.I,
)

DEPENDENT_FOLLOWUP = re.compile(
    r"\b(?:it|its|that|those|them|what about|how about|and for|instead|why\??$|how so|use it|use that|bring it)\b",
    re.I,
)


CARD_TERMS = {
    "student_transit": "crosses in front planet briefly dim stellar transit crossing",
    "student_light_curve": "plot graph chart stellar brightness versus time axes",
    "student_kepler": "Kepler telescope mission planet hunt",
    "student_tess": "TESS telescope survey satellite mission",
    "student_habitable_zone": "Goldilocks orbit liquid water life organisms habitable zone",
    "student_satellite_context": "interpreting photographs pictures from orbit dates scale orientation",
    "student_false_color": "infrared vegetation forests crimson leaves bands visible colors",
    "student_moon_environment": "lunar surface astronauts breathe outside shelter pressure habitat",
    "student_water_recycling": "ISS lunar reuse recovery recycling drinking water space station",
    "student_life_support": "spacecraft breathable air cabin conditions crew keeps people alive besides oxygen",
    "student_keyboard": "keyboard keys mouse pointing device navigate",
    "student_labels": "screen reader assistive technology input descriptive button form control",
}
MISSION_DOMAIN = re.compile(r"\b(moon|lunar|astronauts?|crew(?:members?)?|eva|oxygen|hydration|consumables?|space mission|mission simulator)\b", re.I)
MISSION_RESOURCE = re.compile(r"\b(water|food|oxygen|crew|days?|hours?|reserve|kit|pack|bring)\b", re.I)
NUMBER_WORDS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety".split(), [*range(21),30,40,50,60,70,80,90]))
NUMBER_PATTERN = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")(?:[- ](one|two|three|four|five|six|seven|eight|nine))?\b")

def normalized_numbers(question):
    def replace(m):
        return str(NUMBER_WORDS[m[1]] + NUMBER_WORDS.get(m[2], 0))
    return NUMBER_PATTERN.sub(replace, question.casefold())

def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.casefold()) if w not in STOP_WORDS]


def validate_chat_payload(payload):
    """Validate Student Chatbot POST payload."""
    if not isinstance(payload, dict):
        raise ValueError("Send a JSON object.")
    allowed = {"question", "history", "mission_state", "card_id"}
    extra = set(payload) - allowed
    if extra:
        raise ValueError(f"Unsupported field(s): {', '.join(sorted(extra))}.")
    question = payload.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= MAX_CHARS:
        raise ValueError("Enter a question between 1 and 2,000 characters.")
    history = payload.get("history", [])
    if not isinstance(history, list) or len(history) > MAX_HISTORY:
        raise ValueError(f"Supply up to {MAX_HISTORY} earlier questions in history.")
    cleaned_history = []
    for item in history:
        if not isinstance(item, str) or not 1 <= len(item.strip()) <= MAX_CHARS:
            raise ValueError("Each history entry must be a non-empty string up to 2,000 characters.")
        cleaned_history.append(item.strip())
    card_id = payload.get("card_id")
    if card_id is not None and not isinstance(card_id, str):
        raise ValueError("card_id must be a string.")
    mission_state = payload.get("mission_state")
    if mission_state is not None and not isinstance(mission_state, dict):
        raise ValueError("mission_state must be a JSON object.")
    return {
        "question": question.strip(),
        "history": cleaned_history,
        "card_id": card_id,
        "mission_state": mission_state,
    }


def _extract_simulation_overrides(question, baseline_state=None):
    """Extract crew size, duration, EVA hours, or scenario cues from student prompts."""
    overrides = dict(baseline_state) if isinstance(baseline_state, dict) else {}
    lower = normalized_numbers(question)
    crew_match = re.search(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(?:-\s*)?(?:crew(?:members?)?|astronauts?|people|person)\b", lower)
    days_match = re.search(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(?:-\s*)?days?\b", lower)
    eva_match = re.search(r"\b(\d{1,3})\s*(?:-\s*)?hours?\b.{0,20}\beva\b|\beva\b.{0,20}\b(\d{1,3})\s*hours?\b", lower)
    if re.search(r"\b(?:a few|several|some|many)\s+(?:astronauts?|crew|people|days?)\b|\b\d+\s*(?:to|or|–|-)\s*\d+\s*(?:days?|astronauts?|people|crew)", lower):
        raise SimulationError("Choose one exact crew size and duration.")
    reserve = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:%|percent)\s*(?:extra|reserve|contingency)", lower)
    if reserve:
        overrides["reserve_fraction"] = float(reserve[1]) / 100
    if not crew_match:
        crew_match = re.search(r"\bcrew of (\d+)\b", lower)
    if re.search(r"\b(?:hundred|thousand|million|half)\b", lower) or any(
        m and "." in m.group(1) for m in (crew_match, days_match)
    ):
        raise SimulationError("Please enter a whole number of crew and days within the supported range.")
    if crew_match:
        overrides["crewmembers"] = int(crew_match.group(1))
    if days_match:
        overrides["duration_days"] = int(days_match.group(1))
    if eva_match:
        hours = int(eva_match.group(1) or eva_match.group(2))
        crew = overrides.get("crewmembers", 2 if "eva" in lower and not crew_match else 4)
        overrides["eva_crewmember_hours"] = float(crew * hours)
        if "scenario_id" not in overrides and not days_match:
            overrides["scenario_id"] = "lunar_eva_excursion"
            overrides["crewmembers"] = crew
    if "planetary water" in lower or "early planetary" in lower or "hygiene water" in lower:
        overrides["water_profile"] = "early_planetary_water"
    elif "potable water" in lower or "nominal iva" in lower:
        overrides["water_profile"] = "bvad_nominal_iva"
    if "packaged food" in lower or "iss food" in lower:
        overrides["food_profile"] = "iss_packaged_food_reference"
    elif "dry food" in lower:
        overrides["food_profile"] = "bvad_nominal_iva"
    return overrides


class StudentChatbot:
    """Grounded student assistant combining Learning Cards and interactive Mission Simulation."""

    def __init__(self, store=None):
        self.store = store if store is not None else StudentKnowledgeStore()
        self.simulator = MissionSimulator(self.store)
        self.documents = self._build_index()

    def _build_index(self):
        docs = []
        for card in self.store.cards:
            terms = " ".join(t["term"] for t in card.get("entry_terms", []))
            glossary_hits = " ".join(
                row["term"]
                for row in self.store.glossary
                if card["card_id"] in row.get("cards", "").split(";")
            )
            terms += " " + CARD_TERMS.get(card["card_id"], "")
            docs.append(
                {
                    "kind": "card",
                    "id": card["card_id"],
                    "title": card["question"],
                    "text": card["answer"],
                    "record": card,
                    "tokens": tokenize(
                        f"{card['question']} {card['answer']} {terms} {glossary_hits}"
                    ),
                    "phrase": f"{card['question']} {card['answer']} {terms}".casefold(),
                }
            )
        for guide in self.store.navigation_guides:
            steps = " ".join(guide.get("steps", []))
            docs.append(
                {
                    "kind": "guide",
                    "id": guide["guide_id"],
                    "title": guide["title"],
                    "text": steps,
                    "record": guide,
                    "tokens": tokenize(f"{guide['title']} {steps}"),
                    "phrase": f"{guide['title']} {steps}".casefold(),
                }
            )
        for el in MISSION_ELEMENTS:
            params_text = " ".join(
                f"{self.store.params_by_id[p]['label']} {self.store.params_by_id[p]['unit']}"
                for p in el["parameter_ids"]
                if p in self.store.params_by_id
            )
            docs.append(
                {
                    "kind": "element",
                    "id": el["element_id"],
                    "title": el["name"],
                    "text": f"{el['summary']} Bring: {el['what_to_bring']} Use: {el['what_to_use_it_for']}",
                    "record": el,
                    "tokens": tokenize(
                        f"{el['name']} {el['summary']} {el['what_to_bring']} {el['what_to_use_it_for']} {params_text}"
                    ),
                    "phrase": f"{el['name']} {el['what_to_bring']} {el['what_to_use_it_for']}".casefold(),
                }
            )

        df = {}
        for doc in docs:
            for token in set(doc["tokens"]):
                df[token] = df.get(token, 0) + 1
        n_docs = len(docs)
        self.idf = {tok: math.log((n_docs + 1) / (freq + 1)) + 1.0 for tok, freq in df.items()}
        for doc in docs:
            tf = {}
            for tok in doc["tokens"]:
                tf[tok] = tf.get(tok, 0) + 1
            vec = {tok: count * self.idf[tok] for tok, count in tf.items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            doc["vec"] = {tok: v / norm for tok, v in vec.items()}
            doc["token_set"] = set(doc["tokens"])
        return docs

    def _score_documents(self, query):
        q_tokens = tokenize(query)
        q_lower = query.casefold()
        if not q_tokens:
            return []
        q_tf = {}
        for tok in q_tokens:
            q_tf[tok] = q_tf.get(tok, 0) + 1
        q_vec = {tok: count * self.idf.get(tok, 0.0) for tok, count in q_tf.items() if tok in self.idf}
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
        q_vec = {tok: v / q_norm for tok, v in q_vec.items()}

        scored = []
        for doc in self.documents:
            cos = sum(q_vec.get(tok, 0.0) * weight for tok, weight in doc["vec"].items())
            overlap = len(set(q_tokens) & doc["token_set"]) / max(1, len(set(q_tokens)))
            bonus = 0.0
            if doc["kind"] == "card":
                for term_entry in doc["record"].get("entry_terms", []):
                    if term_entry["term"].casefold() in q_lower:
                        bonus += 0.12
            if doc["title"].casefold() in q_lower or any(
                w in doc["title"].casefold() for w in q_tokens if len(w) > 3
            ):
                bonus += 0.10
            if doc["kind"] == "card":
                synonyms = set(tokenize(CARD_TERMS.get(doc["id"], "")))
                bonus += sum(self.idf.get(t, 0) for t in synonyms.intersection(q_tf)) / max(1, sum(self.idf.get(t, 0) for t in q_tf))
            score = 0.65 * cos + 0.35 * overlap + bonus
            if score > 0:
                scored.append((score, doc))
        scored.sort(key=lambda item: (-item[0], item[1]["id"]))
        return scored

    def _abstain(self, reason, follow_ups=None, citations=None):
        return {
            "model": MODEL_VERSION,
            "scope": "student_cards_and_simulation",
            "status": "insufficient_evidence",
            "answer_mode": "scope_boundary",
            "answer": reason,
            "learning_cards": [],
            "navigation_guides": [],
            "mission_elements": [],
            "simulation": None,
            "follow_ups": follow_ups
            or [
                "What elements should I bring for a 4-person, 30-day lunar mission?",
                "What is a transit?",
                "Why do astronauts need a protected habitat on the Moon?",
            ],
            "citations": citations or [],
        }

    def answer(self, payload):
        """Answer a student question using Learning Cards, Guides, Glossary, and Mission Simulation."""
        req = validate_chat_payload(payload)
        raw_question = req["question"]
        history = req["history"]
        card_id = req["card_id"]
        mission_state = req["mission_state"]

        if UNSUPPORTED_REQUEST.search(raw_question):
            qa_ids = []
            if "98%" in raw_question and "water_recycling" in " ".join(self.store.cards_by_id):
                card = self.store.cards_by_id["student_water_recycling"]
                qa_ids = card.get("evidence_passage_ids", [])
            return self._abstain(
                "This educational chatbot cannot invent certified launch manifests, habitat costs, "
                "radiation safety guarantees, private student records, or transfer ISS recycling rates "
                "to the Moon without missing system engineering inputs. Ask about a Learning Card concept "
                "or run the educational mission simulation with explicit crew, days, and element choices.",
                citations=self.store.resolve_citations(qa_ids, limit=2),
            )

        if EXPLORER_LITERATURE_REDIRECT.search(raw_question):
            return self._abstain(
                "Academic papers, DOI searches, and the full scientific document collection belong to "
                "Ask NVIP and Scientific Literature for Explorer and Researcher workflows. This Student "
                "Chatbot focuses on Learning Cards, UI Navigation Guides, and the Space Mission Simulator."
            )

        effective_query = raw_question
        if history and DEPENDENT_FOLLOWUP.search(raw_question):
            effective_query = f"{raw_question} {history[-1][:240]}"
        elif card_id and card_id in self.store.cards_by_id and DEPENDENT_FOLLOWUP.search(raw_question):
            effective_query = f"{raw_question} {self.store.cards_by_id[card_id]['question']}"

        if not tokenize(effective_query):
            return self._abstain(
                "Please ask a specific question about a learning card topic (such as transits, light curves, "
                "satellite false-color bands, or Moon habitats) or about elements for a space simulation mission."
            )

        scored = self._score_documents(effective_query)
        best_score = scored[0][0] if scored else 0.0
        norm_query = " ".join(tokenize(raw_question))
        exact_card_match = any(
            doc["kind"] == "card" and " ".join(tokenize(doc["title"])) == norm_query
            for _, doc in scored[:3]
        )
        explicit_kit_or_calc = bool(
            re.search(
                r"\b(elements?|bring|pack|use it for|what to use|calculate|how much|how many|simulat(?:e|ion)|kit|crew)\b",
                effective_query,
                re.I,
            )
        )
        followup = bool(history and DEPENDENT_FOLLOWUP.search(raw_question))
        mission_context = followup and any(MISSION_CUE.search(q) and MISSION_DOMAIN.search(q) for q in history)
        conceptual = re.match(r"^(?:why|does|is|can)\b", raw_question, re.I) and not re.search(r"\b(?:calculate|simulate|pack|bring|how much|how many)\b", raw_question, re.I)
        is_mission = not exact_card_match and not conceptual and (
            (bool(MISSION_DOMAIN.search(raw_question)) and bool(MISSION_CUE.search(raw_question) or explicit_kit_or_calc))
            or (mission_context and bool(MISSION_RESOURCE.search(raw_question)))
            or bool(re.search(r"\bhow much (?:water|food|oxygen)\b", raw_question, re.I)
                    and re.search(r"\b(?:days?|people|person|astronauts?|crew)\b", raw_question, re.I))
        )

        # If neither the mission trigger nor any learning card/guide/element matches strongly, abstain cleanly.
        if not is_mission and best_score < 0.22:
            return self._abstain(
                "I could not match that question to the Student Learning Cards, Navigation Guides, or Space Mission "
                "Simulation dataset. For broader scientific papers and reference documents, use Ask NVIP (Explorer RAG)."
            )

        top_cards = [
            doc["record"] for score, doc in scored if doc["kind"] == "card" and score >= 0.20
        ][:3]
        if card_id and DEPENDENT_FOLLOWUP.search(raw_question) and card_id in self.store.cards_by_id and all(
            c["card_id"] != card_id for c in top_cards
        ):
            top_cards = [self.store.cards_by_id[card_id]] + top_cards[:2]

        top_guides = [
            doc["record"] for score, doc in scored if doc["kind"] == "guide" and score >= 0.28
        ][:2]

        matched_elements = [
            doc["record"] for score, doc in scored if doc["kind"] == "element" and score >= 0.22
        ][:5]

        simulation_result = None
        if is_mission:
            from AI.studentchatbot.simulator import validate_simulation_payload
            try:
                overrides = dict(mission_state or {})
                if mission_context:
                    for prior in history:
                        if MISSION_DOMAIN.search(prior) or MISSION_RESOURCE.search(prior):
                            overrides = _extract_simulation_overrides(prior, overrides)
                overrides = _extract_simulation_overrides(raw_question, overrides)
                simulation_result = self.simulator.run(validate_simulation_payload(overrides, self.store))
            except (ValueError, OverflowError) as error:
                return self._abstain(f"Please clarify your mission inputs. {error}")

            # Ensure relevant simulation learning cards accompany mission responses.
            for cid in simulation_result["learning_cards"]:
                card = self.store.cards_by_id.get(cid["card_id"])
                if card and all(existing["card_id"] != card["card_id"] for existing in top_cards):
                    top_cards.append(card)
            top_cards = top_cards[:3]

            # Highlight elements mentioned or required for this scenario.
            if not matched_elements or re.search(r"\b(bring|pack|elements?|items?|kit|mission)\b", effective_query, re.I):
                matched_elements = [
                    self.store.elements_by_id[el["element_id"]]
                    for el in simulation_result["packed_elements"]
                    if el["element_id"] in self.store.elements_by_id
                ]

            checklist_lines = [
                f"- {el['name']}: Bring {el['what_to_bring']} -> Use it for: {el['what_to_use_it_for']}"
                for el in matched_elements
            ]
            calc_lines = []
            for calc in simulation_result["calculations"]:
                val = calc["baseline_amount"]
                if isinstance(val, dict):
                    qty = f"{val['min']}–{val['max']} {calc['unit']}"
                else:
                    qty = f"{val} {calc['unit']}"
                total = calc["total_with_reserve"]
                if isinstance(total, dict):
                    total = f"{total['min']}–{total['max']}"
                calc_lines.append(f"- {calc['label']}: baseline {qty}; with reserve {total} {calc['unit']} ({calc['formula']})")

            answer_parts = [
                f"Mission Simulation — {simulation_result['scenario_title']} "
                f"({simulation_result['inputs']['crewmembers']} crew, {simulation_result['inputs']['duration_days']} days):",
                "What elements to bring and what to use each for:\n" + "\n".join(checklist_lines),
                "Baseline NASA reference quantities (profile-separated):\n" + "\n".join(calc_lines),
                "Note: " + simulation_result["limitations"],
            ]
            answer_text = "\n\n".join(answer_parts)
            answer_mode = "mission_simulation"
            ev_ids = [
                pid
                for c in simulation_result["citations"]
                for pid in (c["passage_id"],)
            ] + [pid for c in top_cards for pid in c.get("evidence_passage_ids", [])]
            follow_ups = [
                "How does early_planetary_water change the water requirement?",
                "Can I assume 98% ISS water recycling for this Moon base?",
                "What happens if we add a 2-crew 6-hour EVA?",
            ]
        elif top_guides and (not top_cards or scored[0][1]["kind"] == "guide"):
            primary = top_guides[0]
            steps_text = " ".join(f"{i + 1}) {step}" for i, step in enumerate(primary["steps"]))
            answer_text = (
                f"{primary['title']}: {steps_text} "
                f"(Availability status: {primary.get('availability', 'available')})."
            )
            answer_mode = "navigation_guide"
            ev_ids = primary.get("evidence_passage_ids", [])
            follow_ups = [
                "How should I read a satellite image?",
                "Why can plants look red in a satellite image?",
                "What elements should I bring for a 30-day lunar mission?",
            ]
        elif top_cards:
            primary = top_cards[0]
            answer_text = f"{primary['answer']}"
            if len(top_cards) > 1:
                answer_text += f"\n\nRelated learning card — {top_cards[1]['question']} {top_cards[1]['answer']}"
            answer_mode = "learning_card"
            ev_ids = [pid for card in top_cards for pid in card.get("evidence_passage_ids", [])]
            follow_ups = [
                f"How does '{primary['question']}' connect to the lunar space simulation?",
                "Show me another learning card concept.",
                "What elements do I need to bring for a Moon habitat mission?",
            ]
        elif not matched_elements:
            return self._abstain("I could not match that question to a documented student activity.")
        else:
            primary_el = matched_elements[0]
            answer_text = (
                f"{primary_el['name']}: Bring {primary_el['what_to_bring']} "
                f"Use it for: {primary_el['what_to_use_it_for']} "
                f"Limits: {primary_el['exclusions']}"
            )
            answer_mode = "mission_element"
            ev_ids = [
                pid
                for p in primary_el["parameter_ids"]
                if p in self.store.params_by_id
                for pid in self.store.params_by_id[p].get("evidence_passage_ids", [])
            ]
            follow_ups = [
                "Run the full 4-crew 30-day Moon mission checklist.",
                "Why do astronauts need a protected habitat on the Moon?",
            ]

        cards_out = [
            {
                "card_id": c["card_id"],
                "question": c["question"],
                "answer": c["answer"],
                "level": c.get("level", "introductory"),
                "source_document_id": c.get("source_document_id", ""),
                "entry_terms": [t["term"] for t in c.get("entry_terms", [])],
            }
            for c in top_cards
        ]
        guides_out = [
            {
                "guide_id": g["guide_id"],
                "title": g["title"],
                "steps": g.get("steps", []),
                "availability": g.get("availability", ""),
            }
            for g in top_guides
        ]
        elements_out = [
            {
                "element_id": el["element_id"],
                "name": el["name"],
                "bring_priority": el["bring_priority"],
                "what_to_bring": el["what_to_bring"],
                "what_to_use_it_for": el["what_to_use_it_for"],
                "exclusions": el["exclusions"],
            }
            for el in matched_elements
        ]

        return {
            "model": MODEL_VERSION,
            "scope": "student_cards_and_simulation",
            "status": "answered",
            "answer_mode": answer_mode,
            "answer": answer_text,
            "learning_cards": cards_out,
            "navigation_guides": guides_out,
            "mission_elements": elements_out,
            "simulation": simulation_result,
            "follow_ups": follow_ups,
            "citations": self.store.resolve_citations(ev_ids, limit=3),
        }


@lru_cache(maxsize=1)
def get_student_chatbot():
    """Lazily initialize and cache the singleton StudentChatbot instance."""
    return StudentChatbot()
