"""The signed-in assistant dispatches only the tools offered to the caller's role."""
import json
import os
from pathlib import Path
import re

from AI.studentchatbot.chatbot import get_student_chatbot
from AI.rag.assistant import get_assistant
from AI.rag import feed
from AI.rag.discovery import knowledge, papers
from AI.studentchatbot.simulator import validate_simulation_payload

ROUTE="/api/assistant/ask"
EVIDENCE_ROUTE="/api/pilot/evidence"
TOOLS={"student":{"navigate","cards","mission"}, "researcher":{"navigate","papers","research","priority"}}
CARDS=json.loads((Path(__file__).parent/"studentchatbot"/"arabic_cards.json").read_bytes())
# Put named destinations before broad terms shared by several tools.
NAV = [
    ("workspace", r"workspace|colleague|message|زميل|لزميل|محادث|مساح[ةه]|رسالة", "Private research workspaces", "مساحات البحث الخاصة"),
    ("priority", r"priorit|follow[ -]?up|اولو|متابع|ترتيب المرشح", "Candidate follow-up", "أولوية متابعة المرشحين"),
    ("assistant", r"assistant|ask nvip|cited answer|citation|المساعد|اجاب[ةه] بمراجع|اقتباس", "Cited research answers", "إجابات بمراجع"),
    ("papers", r"papers?|journal|literature|publications?|اوراق|ابحاث|دوري[ةه]|مقالات", "Scientific literature", "المراجع العلمية"),
    ("lightcurves", r"light[ -]?curves?|photometr|stellar brightness|منحن.*الضوء|سطوع النجم", "Light Curve Lab", "مختبر منحنيات الضوء"),
    ("gallery", r"gallery|example (?:images?|scenes?)|معرض|صور تجريبية", "Satellite gallery", "معرض صور الأقمار الصناعية"),
    ("compare", r"satellite|imagery|images?|صورت|صور|الارض|الغطاء النباتي", "Compare satellite images", "مقارنة صور الأقمار الصناعية"),
    ("builder", r"dashboard|لوحة (?:معلومات|بيانات)|لوح[ةه] التحكم", "Dashboard Builder", "بناء لوحة المعلومات"),
    ("analytics", r"analytics|statistics|احصا|التحليلات|تحليل البيانات", "Scientific analytics", "التحليلات العلمية"),
    ("catalog", r"catalog|candidate|كتالوج|فهرس|مرشح", "Exoplanet catalog", "فهرس الكواكب المرشحة"),
    ("student", r"cards?|mission|simulat|بطاق|مهم|محاك", "Learning cards and lunar missions", "بطاقات التعلم والمهام القمرية"),
    ("accessibility", r"accessibility|narrat|speech rate|قارئ|النطق|الاتاحة", "Accessibility and sound", "إمكانية الوصول والصوت"),
    ("account", r"account|profile|password|settings|حساب|ملفي|الاعدادات|كلمة المرور", "Account and settings", "الحساب والإعدادات"),
    ("methodology", r"methodology|behind the science|منهجي|وراء العلم", "Behind the Science", "المنهجية العلمية"),
    ("hub", r"\bhub\b|\bhome\b|\bstart\b|رئيسي|البداي|ابدا", "Exploration hub", "مركز الاستكشاف"),
]
RESTRICTED = {"papers", "workspace", "priority", "assistant", "lightcurves", "analytics", "builder"}


def navigation_text(question):
    # Match Arabic search spellings with/without diacritics and variant forms of alif.
    question = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", question.casefold())
    return question.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي"}))


def evidence(payload):
    """Return excerpts for the authenticated staging generator. No credentials enter the prompt."""
    if not isinstance(payload, dict) or set(payload) != {"question", "language"}:
        raise ValueError("Supply the question and language.")
    question, language = payload["question"], payload["language"]
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000 or language not in ("ar", "en"):
        raise ValueError("Use a question of 1 to 2,000 characters in English or Arabic.")
    if language == "ar":
        fresh = feed.evidence(question)
        if fresh:
            return fresh
        directory = os.environ.get("NVIP_MULTILINGUAL_INDEX")
        if not directory:
            return []
        from AI.rag.multilingual import get_index
        index = get_index(directory)
        if os.environ.get("NVIP_ARABIC_CONTEXT_PILOT") == "1":
            return index.contextual_evidence(question)
        if os.environ.get("NVIP_ARABIC_RETRIEVAL_PILOT") == "1":
            return index.arabic_evidence(question)
        return index.evidence(question, full_attribution=True)
    _, data = knowledge({"q": question, "limit": "3"})
    return [{"title": r["title"], "document_id": r["documentId"], "passage_id": r["passageId"],
             "source_url": r["url"], "quote": r["approvedPassage"], "locator": r["locator"],
             "required_notice": r["provenance"], "license_url": r["licenseUrl"]} for r in data["results"]]


def answer(role,payload):
    if role in ("student","explorer"): role="student"
    if role not in TOOLS:
        return 401,{"error":"Sign in to use the assistant."}
    if not isinstance(payload,dict) or set(payload)-{"question","tool","language","history"}:
        raise ValueError("Use question, language, tool and optional history.")
    question=payload.get("question")
    if not isinstance(question,str) or not 1<=len(question.strip())<=2000:
        raise ValueError("Enter a question of 1 to 2,000 characters.")
    language=payload.get("language","en")
    if language not in ("en","ar"):
        raise ValueError("Choose English or Arabic.")
    tool=payload.get("tool","navigate")
    if not isinstance(tool,str) or tool not in TOOLS[role]:
        return 403,{"error":"This tool is unavailable for this account."}
    history=payload.get("history",[])
    if not isinstance(history,list) or len(history)>6 or any(not isinstance(q,str) or not 1<=len(q)<=2000 for q in history):
        raise ValueError("Supply up to six earlier questions.")
    arabic=language=="ar"
    def reply(en,ar,status="answered",route=None,citations=None):
        return 200,dict(status=status,answer=ar if arabic else en,route_key=route,citations=citations or [],language=language)
    if tool=="navigate":
        query = navigation_text(question)
        for route, pattern, en, ar in NAV:
            if re.search(pattern, query):
                if route in RESTRICTED and role=="student":
                    return reply("This tool requires a Researcher account.","تتطلب هذه الأداة حساب باحث.","unavailable")
                return reply(en,ar,route=route)
        return reply("Which page or activity are you looking for?","تريد فتح أي صفحة أو تجربة أي نشاط؟","clarify")
    if tool=="priority":
        return reply("Open AI Analysis Lab and choose Research Prioritization. The rubric lists the evidence for follow-up.",
                     "افتح مختبر التحليل واختر أولوية البحث لعرض أسباب اقتراح متابعة المرشح.",route="priority")
    if tool in ("cards","mission"):
        student=get_student_chatbot()
        if tool == "mission":
            # Handle an explicit inventory, leaving unknown quantities unknown.
            crew = re.search(r"(\d+)\s*(?:crew|astronauts?|people|رواد|أشخاص|اشخاص|أفراد)", question, re.I)
            days = re.search(r"(\d+)\s*(?:days?|يوم|أيام|ايام)", question, re.I)
            water = re.search(r"water|ماء|مياه|ميه|مية", question, re.I)
            amount = re.search(r"(?<![\d.,-])(\d+(?:\.\d+)?)\s*(?:kg|كجم|كيلوغرام|كيلو)\s*(?:of\s+|من\s+)?(?:water|الماء|ماء|مياه|ميه|مية)", question, re.I)
            if crew and days and water and amount:
                reserve = re.search(r"(\d+(?:\.\d+)?)\s*[%٪]\s*(?:reserve|احتياطي)", question, re.I)
                if ('%' in question or '٪' in question) and not reserve:
                    return reply("Please specify the reserve as 10% reserve, for example.",
                                 "حدد نسبة الاحتياطي مثل 10٪ احتياطي.", "clarify", "student")
                inputs = validate_simulation_payload({
                    "crewmembers": int(crew[1]), "duration_days": int(days[1]),
                    "water_profile": "early_planetary_water",
                    "reserve_fraction": float(reserve[1])/100 if reserve else 0,
                    "supplies": {"planetary_total_water": {"amount": float(amount[1]), "unit": "kg"}},
                }, student.store)
                simulation = student.simulator.run(inputs)
                row = next(x for x in simulation["readiness"]["resources"] if x["parameter_id"] == "planetary_total_water")
                goal, available = row["required_with_reserve"], row["available"]
                short = max(0, round(goal - available, 4))
                return reply(
                    f"Early planetary water profile · {available:g} kg packed, {row['baseline']} kg baseline, "
                    f"{goal} kg including reserve. Coverage {row['coverage_percent']}%. "
                    f"Shortfall {short} kg. Overall readiness needs the other supplies.",
                    f"وفق نموذج المياه للبعثات الكوكبية، المتاح {available:g} كجم والاحتياج الأساسي {row['baseline']} كجم. "
                    f"المطلوب بالاحتياطي {goal} كجم. التغطية {row['coverage_percent']}٪ والعجز {short} كجم. "
                    "يلزم فحص باقي الموارد لتحديد الجاهزية.",
                    route="student", citations=simulation["citations"])
        if not arabic:
            result=student.answer({"question":question,"history":history})
            return 200,dict(status=result["status"],answer=result["answer"],citations=result["citations"],
                            route_key="student",language=language)
        if tool=="mission":
            crew=re.search(r"(\d+)\s*(?:رواد|أفراد|افراد|أشخاص|اشخاص)",question)
            days=re.search(r"(\d+)\s*(?:يوما|يوم|أيام|ايام)",question)
            water=re.search(r"ماء|الماء|ميه|مياه|مية",question)
            if not (crew and days and water):
                return reply("","حدد عدد رواد الفضاء ومدة المهمة بالأيام واذكر المورد المطلوب. يمكنك إدخال إمداداتك في المحاكي.","clarify","student")
            inputs=validate_simulation_payload({"crewmembers":int(crew[1]),"duration_days":int(days[1]),"water_profile":"early_planetary_water"},student.store)
            simulation=student.simulator.run(inputs)
            water_row=next(row for row in simulation["calculations"] if row["parameter_id"]=="planetary_total_water")
            return reply("",f"احتياج الماء الأساسي للطاقم في السيناريو المحدد هو {water_row['baseline_amount']} {water_row['unit']}. يعرض المحاكي الاحتياطي والافتراضات والمصادر.",
                         route="student",citations=simulation["citations"])
        matches=[(key,text) for key,pattern,text in CARDS if re.search(pattern,question,re.I)]
        if len(matches)==1:
            key,text=matches[0]
            card=student.store.cards_by_id[key]
            return reply("",text,route="student",citations=student.store.resolve_citations(card["evidence_passage_ids"]))
        return reply("","لم أجد بطاقة واحدة تدعم إجابة محددة. اختر بطاقة أو وضّح الموضوع.","insufficient_evidence","student")
    if tool=="papers":
        _,data=papers({"q":question,"limit":"4"})
        refs=[dict(title=p["title"],source_url=p["url"],document_id=p["id"],locator=p.get("publicationDate"),publicationDate=p.get("publicationDate")) for p in data["results"]]
        if not refs: return reply("No papers found.","لم أعثر على مراجع مطابقة.","insufficient_evidence","papers")
        return reply("Matching research publications.","هذه الأبحاث المطابقة لطلبك.","sources","papers",refs)
    if arabic and (os.environ.get("NVIP_MULTILINGUAL_INDEX") or feed.enabled()):
        refs = evidence({"question": question, "language": language})
        if not refs:
            return reply("", "لا توجد مقاطع موثوقة لهذا السؤال.", "insufficient_evidence", "assistant")
        return reply("","هذه مقاطع مرشحة من المراجع باللغة الأصلية. لم تُقيَّم بعد إجابة عربية مولّدة لهذا السؤال.","sources","assistant",refs)
    if arabic:
        return reply("","البحث متعدد اللغات غير مهيأ حالياً. يمكنك فتح مكتبة المراجع أو طرح السؤال بالإنجليزية.","unavailable","papers")
    result=get_assistant().answer(question)
    return 200,dict(status=result["status"],answer=result["answer"],citations=result["citations"],language=language,route_key="assistant")
