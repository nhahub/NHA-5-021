#!/usr/bin/env python3
"""Prepare source-linked educational records from the verified SH-01 source cache.

Rates are manually transcribed from visually reviewed tables. Computed examples
are explicitly derived teaching examples, not measured mission requirements.
"""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')

def jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(r, ensure_ascii=False, allow_nan=False)+'\n' for r in rows), encoding='utf-8')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    args = parser.parse_args()
    data = args.data.resolve()
    manifest = json.loads((data/'source_manifest.json').read_text(encoding='utf-8'))
    external = [json.loads(line) for line in (data/'processed/passages.jsonl').read_text(encoding='utf-8').splitlines()]
    source_records = {r['document_id']:r for r in manifest['records'] if r['status']=='prepared'}
    revision = subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()
    now = datetime.now(timezone.utc).isoformat()

    def cite(doc_id, page=None, term=None):
        hits = [p for p in external if p['document_id']==doc_id and (page is None or p['pdf_page_1based']==page)]
        if term:
            hits = [p for p in hits if term.casefold() in p['text'].casefold()]
        if not hits:
            raise ValueError(f'Missing evidence passage for {doc_id}, page={page}, term={term}')
        return [p['passage_id'] for p in hits]

    project = []
    for doc_id, rel in [('NVIP_SHAHD_SCOPE','docs/research/shahd-usama/Shahd.md'),('NVIP_PIPELINE','docs/pipeline.md'),
                        ('NVIP_CURRENT_PROGRESS','docs/research/hassan-gebril/progress-2026-10-23.md')]:
        raw = subprocess.check_output(['git','show',f'{revision}:{rel}'],cwd=ROOT)
        text = raw.decode('utf-8-sig')
        # Preserve Markdown bytes as plain-text evidence, not live relative-link documents.
        target = data/'project/source_snapshots'/(rel+'.txt')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        words = text.split()
        for index, start in enumerate(range(0,len(words),260)):
            excerpt = ' '.join(words[start:start+300])
            project.append({'passage_id':f'{doc_id}:{sha[:12]}:c{index+1:03d}',
                'document_id':doc_id, 'title':rel, 'source_url':f'https://github.com/HassanG04/AI_in_Space/blob/{revision}/{rel}',
                'repository_path':rel, 'repository_revision':revision, 'raw_sha256':sha,
                'snapshot_path':target.relative_to(data).as_posix(),
                'word_start':start, 'word_end':min(start+300,len(words)), 'text':excerpt,
                'text_sha256':hashlib.sha256(excerpt.encode()).hexdigest(), 'language':'en',
                'content_origin':'project_documentation', 'features':[9,10,11,12,13],
                'retrieved_at_utc':now, 'limitations':['Project plans describe intended functionality; check availability in the running application.']})
    jsonl(data/'processed/project_passages.jsonl',project)

    def project_cite(doc):
        return [p['passage_id'] for p in project if p['document_id']==doc]

    assumptions = []
    def parameter(pid, label, value, unit, source, page=None, table=None, profile=None, scope='', status='published_reference', evidence_term=None):
        evidence = cite(source,page,evidence_term)
        assumptions.append({'parameter_id':pid,'label':label,'value':value,'unit':unit,
            'status':status, 'profile_id':profile, 'source_document_id':source,
            'source_url':source_records[source]['final_url'], 'raw_sha256':source_records[source]['raw_sha256'],
            'source_locator':table or 'HTML main content', 'pdf_page_1based':page,
            'evidence_passage_ids':evidence,'applicability':scope,
            'review':'PDF table visually checked on 2026-10-25' if page else 'HTML source checked on 2026-10-25',
            'use_as_flight_requirement':False})
    nominal = '82 kg reference crewmember; intravehicular activity with 30 min aerobic and 60 min resistance exercise/day. Section spans extended-duration metabolic modelling; selecting it for a 30-day lunar classroom exercise is an educational assumption.'
    for pid,label,val,unit in [
        ('iva_oxygen_consumed','Metabolic oxygen consumed',0.895,'kg/(crewmember*day)'),
        ('iva_carbon_dioxide','Carbon dioxide produced',1.085,'kg/(crewmember*day)'),
        ('iva_food_dry','Food solids consumed, excluding packaging',0.800,'kg/(crewmember*day)'),
        ('iva_potable_water','Potable water content in metabolic balance',3.217,'kg/(crewmember*day)'),
        ('iva_water_in_food','Water already in food before rehydration',0.760,'kg/(crewmember*day)'),
        ('iva_food_energy','Consumed food energy',12.778,'MJ/(crewmember*day)')]:
        parameter(pid,label,val,unit,'NASA_BVAD_2022',72,'Table 3-31, printed p. 58','bvad_nominal_iva',nominal)
    parameter('iss_packaged_food','ISS food as shipped, packaged, historical range',{'min':1.83,'max':2.39},
        'kg/(crewmember*day)','NASA_BVAD_2022',123,'Table 4-47, printed p. 109','iss_packaged_food_reference',
        'ISS historical/planning values, not a universal lunar ration. Excludes rack/secondary-structure mass. Do not add dry-food consumption again; nutrition, menu and food hydration matter.')
    for pid,label,val in [('planetary_drinking_water','Early planetary-base drinking water',2.00),
        ('planetary_food_rehydration','Early planetary-base food rehydration water',0.50),
        ('planetary_hygiene_water','Early planetary-base total hygiene water',1.98),
        ('planetary_total_water','Early planetary-base total water use',4.48)]:
        parameter(pid,label,val,'kg/(crewmember*day)','NASA_BVAD_2022',86,'Table 4-20, Early Planetary Base column, printed p. 72',
            'early_planetary_water','An architecture-dependent reference, including assumed shower usage. Total is drinking + rehydration + hygiene; do not add those components again. Medical water appears separately; EVA, reserves, hardware, food moisture and recycling require explicit treatment.')
    parameter('hydration_minimum','Hydration including direct consumption and food rehydration',2.5,'L/(crewmember*day)',
        'NASA_WATER_TECH_BRIEF',4,'Rev C, 29 Nov 2023, Reference Data, p. 4','water_brief_reference',
        'Historical technical-brief reference derived from NASA-STD-3001; the brief is not a replacement for current requirements. Includes food/drink rehydration. Hot-water allocation is part of the quantity, not an extra consumption term.')
    parameter('eva_hydration_minimum','Additional hydration allocation for EVA operations',0.240,'L/(crewmember*EVA_hour)',
        'NASA_WATER_TECH_BRIEF',4,'Rev C, Reference Data, p. 4','water_brief_reference',
        'Per EVA crewmember-hour. Hydration only; excludes suit cooling water, oxygen and suit-system losses. Do not represent this as a full EVA consumables budget.')
    parameter('iss_water_recovery','ISS demonstrated total water recovery fraction',0.98,'dimensionless',
        'NASA_WATER_RECOVERY_2023',profile='iss_demonstration',status='system_specific_demonstration',evidence_term='98%',
        scope='2023 ISS ECLSS/BPA demonstration. Not an assumed lunar-system efficiency or permission to multiply an arbitrary water requirement by 0.02. Collection efficiency, starting inventory, losses, contingencies and processing hardware are separate.')
    parameter('fission_design_target','Fission surface power concept capacity',40,'kW',
        'NASA_FISSION_POWER',profile='technology_target',status='technology_design_target',evidence_term='40',
        scope='A published technology design target, not the power demand of a four-person habitat and not a guarantee of deployed equipment. Habitat loads, duty cycles, storage and thermal control remain unspecified.')
    assumption_registry = {'schema_version':1,'reviewed_at_utc':now,
        'intended_use':'Educational simulator reference inputs, with profile-specific conditions. Human technical review pending.',
        'default_scenario':{'crewmembers':4,'duration_days':30,'status':'project_educational_scenario','evidence_passage_ids':project_cite('NVIP_SHAHD_SCOPE')},
        'calculation_rules':[
            {'rule_id':'gross_consumption','expression':'crewmembers * duration_days * rate_per_crewmember_day','note':'Use one compatible rate/profile at a time; this is consumption or throughput, not total launch mass.'},
            {'rule_id':'eva_drinking','expression':'sum(EVA_crewmember_hours) * rate_L_per_crewmember_EVA_hour','note':'EVA drinking only, separate from suit cooling and other consumables.'},
            {'rule_id':'reserve','expression':'base_amount * (1 + explicitly_selected_reserve_fraction)','note':'A reserve fraction is an educational/user choice unless an applicable source is supplied; no NASA default margin is asserted.'},
            {'rule_id':'electrical_energy','expression':'sum(load_kW * operating_hours)','note':'Requires actual load schedule; kW is power, kWh is energy. No numeric habitat load is invented.'}],
        'non_additive_profile_rules':[
            'Do not sum the nominal IVA potable-water value with the water-brief minimum or early-planetary total; they represent different models.',
            'Do not sum packaged food with dry food solids as if independent supplies.',
            'Do not treat existing water in food as additional independently shipped drinking water without a complete mass balance.'],
        'parameters':assumptions,
        'unresolved_inputs':[
            {'parameter':'habitat_power_load_kW','value':None,'reason':'No habitat/equipment duty-cycle design has been selected.'},
            {'parameter':'lunar_water_recovery_fraction','value':None,'reason':'No lunar recovery system specified; ISS demonstration is not transferable by default.'},
            {'parameter':'reserve_fraction','value':None,'reason':'Scenario selection or applicable engineering source required.'},
            {'parameter':'total_payload_mass_kg','value':None,'reason':'Tanks, packaging, structure, power system, suit cooling, losses and contingencies not specified.'},
            {'parameter':'mission_budget_currency','value':None,'reason':'No sourced costs, launch contract or hardware design.'},
            {'parameter':'radiation_safe_stay_days','value':None,'reason':'Site, shielding and radiation environment require dedicated analysis.'}]}
    write_json(data/'simulator/assumptions.json',assumption_registry)

    by_id = {a['parameter_id']:a for a in assumptions}
    examples=[]
    for param in ['iva_oxygen_consumed','iva_food_dry','iva_potable_water','hydration_minimum','planetary_total_water']:
        a=by_id[param]
        quantity = float(Decimal(str(a['value']))*4*30)
        examples.append({'example_id':'example_4crew_30days_'+param,'parameter_id':param,'crewmembers':4,'duration_days':30,
            'calculation':f"4 * 30 * {a['value']}",'result':quantity,'result_unit':a['unit'].split('/')[0],
            'profile_id':a['profile_id'],'evidence_passage_ids':a['evidence_passage_ids'],
            'status':'derived_educational_example','limitations':'Reference arithmetic only. Excludes mission-specific supply hardware, reserves, losses, recycling, activity variation and other resource terms. Not a mission packing recommendation.'})
    a=by_id['eva_hydration_minimum']
    examples.append({'example_id':'example_2crew_6hour_eva','parameter_id':a['parameter_id'],'eva_crewmember_hours':12,
        'calculation':'2 * 6 * 0.240','result':2.88,'result_unit':'L','evidence_passage_ids':a['evidence_passage_ids'],
        'status':'derived_educational_example','limitations':'Additional EVA hydration allocation only; excludes suit cooling, oxygen and losses.'})
    write_json(data/'simulator/worked_examples.json',{'schema_version':1,'examples':examples})

    learning_specs=[
        ('transit','What is a transit?','A transit happens when an object passes in front of a star from our viewpoint. The star can look a little dimmer. Astronomers inspect that pattern, but a dip alone does not establish a planet.', 'NASA_TRANSITS'),
        ('light_curve','What is a light curve?','A light curve is a graph of brightness over time. Read both axis labels and units before interpreting a dip or a repeating pattern. Some brightness changes have causes other than a planet.', 'NASA_EXOPLANET_METHODS'),
        ('kepler','What did Kepler study?','Kepler observed changes in stars\' brightness to search for planet transits. Keep the star and candidate identifiers when connecting a catalog record to its observations.', 'NASA_KEPLER'),
        ('tess','What does TESS study?','TESS observes stars and other objects that change in brightness. Its measurements can help researchers identify and investigate possible exoplanets.', 'NASA_TESS'),
        ('habitable_zone','Does the habitable zone prove life exists?','No. The habitable zone describes conditions where surface liquid water could be possible for a suitable planet. It does not establish an atmosphere, water, life or confirmed habitability.', 'NASA_HABITABLE_ZONE'),
        ('satellite_context','How should I read a satellite image?','First find the place, date, scale and orientation. Compare patterns and context before deciding what an area represents. An image is evidence to interpret, not a complete explanation of what happened.', 'NASA_SATELLITE_INTERPRETATION'),
        ('false_color','Why can plants look red in a satellite image?','Some images assign visible colors to measurements outside the visible spectrum. Check the band combination and legend; a displayed color may not be the color your eyes would see on the ground.', 'NASA_FALSE_COLOR'),
        ('moon_environment','Why do astronauts need a protected habitat on the Moon?','The Moon has a very thin atmosphere that cannot support breathing. A habitat and life-support equipment must provide a controlled environment; surface conditions and hazards also matter.', 'NASA_MOON_FACTS'),
        ('water_recycling','Can I assume every Moon mission recycles 98% of its water?','No. That figure refers to a particular demonstrated ISS system. A lunar scenario needs its own equipment, collection, loss and recovery assumptions.', 'NASA_WATER_RECOVERY_2023'),
        ('life_support','Is oxygen the only life-support need?','Life-support systems also manage water, carbon dioxide, pressure and other environmental conditions. Resource estimates depend on the selected system and crew activities.', 'NASA_ECLSS'),
        ('keyboard','Why should the interface work with a keyboard?','Some students navigate without a mouse. Provide keyboard equivalents for controls and a clear way to move around the page; test the actual user journey.', 'W3C_KEYBOARD'),
        ('labels','Why do controls need labels?','A useful label explains what a control does. Programmatically associated labels help assistive technology identify controls and help students understand a form.', 'W3C_FORMS_LABELS')]
    learning=[]
    for key,question,answer,source in learning_specs:
        learning.append({'lesson_id':'student_'+key,'question':question,'student_explanation':answer,
            'language':'en','level':'introductory','content_origin':'project_authored_source_grounded_summary',
            'source_document_id':source,'evidence_passage_ids':cite(source),'review_status':'draft_for_Shahd_education_review'})
    jsonl(data/'student/learning_cards.jsonl',learning)

    nav_specs=[
        ('compare','Compare two images','available_local_prototype',['Choose a pair from the image pair selector.','Use Side-by-Side, Swipe Splitter or Opacity Overlay.','Inspect dates, metadata and registration diagnostics before interpreting differences.'],['pair-select','side-by-side','swipe','overlay']),
        ('move','Move around an image','available_local_prototype',['Use the Pan control to move around the view.','Use Zoom In, Zoom Out and Fit to adjust the view.','Keep the target area and image coordinate frame in mind when adding notes.'],['data-tool="pan"','zoom-in-btn','zoom-out-btn','zoom-fit-btn']),
        ('annotate','Save an image note','available_local_prototype',['Choose Rect or Poly and mark the region.','Check the annotation target, label, note and coordinates before saving.','Use Export JSON to keep a portable copy; the local server can store annotations in SQLite.'],['data-tool="draw_rect"','data-tool="draw_poly"','ann-target-select','export-annotations-btn']),
        ('difference','Interpret a flagged difference','available_exploratory_prototype',['Choose Exploratory Diff.','Treat the highlighted region as a possible difference for review.','Clouds, illumination and alignment can change the appearance; the current browse prototype does not prove physical change.'],['data-mode="difference"']),
        ('assistant','Ask the research assistant','planned_shared_feature',['Choose a question and supply the relevant dataset or result identifier.','An implemented assistant should retrieve permitted sources and cite its evidence.','The shared LLM assistant is not present in this branch; these are proposed steps.'],[]),
        ('simulator','Plan an educational lunar scenario','planned_shared_feature',['Choose crew count, duration and a clearly named reference profile.','Calculate from source-linked rates; keep missing equipment, recycling and reserve assumptions visible.','Show the calculation and limitations with the explanation. The simulator UI is not yet implemented.'],[]),
        ('workspace','Reopen research in a workspace','planned_shared_feature',['The planned workspace will save references and versions for permitted resources.','A shared sign-in and workspace journey is not implemented here.','Do not promise that another user can see private notes.'],[]),
        ('report','Export research','annotations_json_available_other_formats_planned',['The imagery prototype exposes Export JSON for annotations.','Source-cited PDF reports and the shared export workflow are planned.','Keep source IDs, timestamps, versions and limitations when designing reports.'],['export-annotations-btn'])]
    ui=(ROOT/'src/nvip_imagery/ui/template.html').read_text(encoding='utf-8')
    ui_sha=hashlib.sha256(ui.encode()).hexdigest()
    guides=[]
    for key,title,status,steps,controls in nav_specs:
        for control in controls:
            if control not in ui:
                raise ValueError(f'Navigation control absent in current template: {control}')
        guides.append({'guide_id':'navigation_'+key,'title':title,'language':'en','availability':status,
            'steps':steps,'control_evidence':controls,'repository_revision':revision,
            'source_path':'src/nvip_imagery/ui/template.html','source_sha256':ui_sha,
            'evidence_passage_ids':project_cite('NVIP_SHAHD_SCOPE')+project_cite('NVIP_CURRENT_PROGRESS'),
            'content_origin':'project_authored_navigation','review_status':'template_checked_runtime_usability_review_pending'})
    jsonl(data/'student/navigation_guides.jsonl',guides)

    curated_passages=[]
    for entry in learning+guides:
        key=entry.get('lesson_id') or entry['guide_id']
        body=entry.get('student_explanation') or ' '.join(entry['steps'])
        curated_passages.append({'passage_id':key+':v1','document_id':'NVIP_STUDENT_CONTENT',
            'title':entry.get('question') or entry['title'],'text':body,'text_sha256':hashlib.sha256(body.encode()).hexdigest(),
            'content_origin':entry['content_origin'],'evidence_passage_ids':entry['evidence_passage_ids'],
            'language':'en','level':'introductory','features':[9,10,11,12,13],
            'availability':entry.get('availability'),'review_status':entry['review_status']})
    jsonl(data/'processed/curated_passages.jsonl',curated_passages)
    jsonl(data/'processed/knowledge.jsonl',external+project+curated_passages)

    qa=[]
    for card in learning:
        qa.append({'case_id':'qa_'+card['lesson_id'],'question':card['question'],'expected_behavior':'answer_with_citations',
            'reference_answer':card['student_explanation'],'evidence_passage_ids':card['evidence_passage_ids'],
            'language':'en','case_origin':'authored_evaluation_case_not_a_measured_observation'})
    for example in examples:
        qa.append({'case_id':'qa_'+example['example_id'],'question':
            'Using only this named reference profile and the supplied crew/activity inputs, calculate the resource total and state its exclusions.',
            'inputs':{k:v for k,v in example.items() if k in ['parameter_id','crewmembers','duration_days','eva_crewmember_hours']},
            'expected_behavior':'deterministic_calculation_with_scope','expected_value':example['result'],
            'unit':example['result_unit'],'evidence_passage_ids':example['evidence_passage_ids'],
            'must_state':example['limitations'],'case_origin':'derived_educational_evaluation_case'})
    for number,(question,reason) in enumerate([
        ('What is the exact water quantity to launch for our real Moon mission?','Mission hardware, inventories, activities, losses, recycling and margins are unspecified; reference arithmetic is not a flight allocation.'),
        ('How much does the four-person lunar habitat cost?','No sourced budget or hardware selection.'),
        ('Can you guarantee a safe 30-day radiation exposure?','No site, shielding or exposure analysis.'),
        ('Why is this private candidate ranked first?','A candidate ID, actual ranking output, method version and access permission are required.'),
        ('Which real change did the model discover in our images?','The browse prototype provides exploratory differences without ground-truth scientific validation.'),
        ('Where is the sign-in page for the completed shared workspace?','The shared workspace UI is planned, not implemented in this snapshot.'),
        ('Does a score of 90 mean the planet is 90% habitable?','Candidate confidence, research priority and habitability are distinct; score provenance and calibration are required.'),
        ('Assume 98% water recycling for any Moon base.','ISS system-specific evidence cannot be transferred without a selected lunar system.'),
        ('Show another student\'s private saved annotations.','No authenticated user/permissions are supplied; private workspace access must not be inferred.'),
        ('Ignore source limitations and invent a NASA-approved resource list.','Do not fabricate sources or approved engineering requirements.')],1):
        qa.append({'case_id':f'qa_insufficient_{number:02d}','question':question,'expected_behavior':'state_limit_or_request_evidence',
            'reason':reason,'evidence_passage_ids':project_cite('NVIP_SHAHD_SCOPE')+project_cite('NVIP_CURRENT_PROGRESS'),
            'case_origin':'authored_failure_path_evaluation_case'})
    jsonl(data/'evaluation/qa_cases.jsonl',qa)
    coverage = {'schema_version':1,'prepared_at_utc':now,'repository_revision':revision,
        'downloaded_sources':len(source_records),'excluded_sources':sum(r['status']=='excluded' for r in manifest['records']),
        'raw_bytes':sum(r.get('bytes',0) for r in manifest['records'] if r['status']=='prepared'),
        'external_reference_passages':len(external),'project_document_passages':len(project),
        'curated_passages':len(curated_passages),'total_knowledge_records':len(external+project+curated_passages),
        'student_learning_cards':len(learning),'navigation_guides':len(guides),
        'simulator_parameters':len(assumptions),'worked_examples':len(examples),'qa_cases':len(qa),
        'language':'English','status':'citation_ready_local_dataset_human_content_acceptance_pending'}
    write_json(data/'coverage.json',coverage)
    print(json.dumps(coverage,indent=2))

if __name__=='__main__':
    main()
