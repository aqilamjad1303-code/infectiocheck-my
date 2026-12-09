import pytest
from engine.loader import load_disease
from engine.classifier import classify

D = load_disease("dengue_fever")


def run(**a):
    return classify(D, a)


def cat(r, label):
    return next(c for c in r.categories if c.label == label).value.name


# ---- clinical criteria -------------------------------------------------
def test_positive_clinical_1_1_gives_suspected():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes")
    assert r.classification == "Suspected" and r.status == "CLASSIFIED"


def test_positive_clinical_1_2i_pathway_alone_gives_suspected():
    r = run(fever_any="yes", nausea_vomiting="yes", tourniquet_positive="yes")
    assert r.classification == "Suspected"


def test_multiple_pathways_both_match():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", nausea_vomiting="yes", leukopenia="yes")
    assert r.classification == "Suspected"
    assert dict((n.label, n.value.name) for n in [
        t for c in r.categories for t in c.trace.walk() if t.kind == "def"
    ]).get("Clinical case definition 1.1 (Dengue Fever)") == "TRUE"


def test_negative_clinical_only_one_symptom():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_retro_orbital_pain="no", sym_myalgia="no",
            sym_arthralgia="no", sym_rash="no", sym_mild_haemorrhagic="no",
            nausea_vomiting="no", aches_pains="no", leukopenia="no", tourniquet_positive="no")
    assert r.status == "NOT_MET" and cat(r, "Suspected") == "FALSE"


def test_unknown_fever_blocks_classification_but_lists_missing():
    r = run(sym_headache="yes", sym_myalgia="yes")
    assert r.status == "INSUFFICIENT_INFORMATION"
    assert "fever_high_grade" in [m["key"] for m in r.missing_info]


# ---- laboratory --------------------------------------------------------
@pytest.mark.parametrize("lab", ["lab_ns1", "lab_igm_seroconversion", "lab_igg_seroconversion", "lab_pcr",
                                 "lab_virus_isolation", "lab_antigen_tissue_postmortem"])
def test_each_listed_lab_criterion_confirms_with_clinical_match(lab):
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", **{lab: "positive"})
    assert r.classification == "Confirmed" and not r.pending_higher


def test_positive_lab_alone_does_not_confirm():
    r = run(lab_ns1="positive")
    assert r.classification != "Confirmed" and cat(r, "Confirmed") == "UNKNOWN"


def test_clinical_negative_with_positive_lab_not_confirmed():
    r = run(fever_high_grade="no", fever_any="no", lab_ns1="positive")
    assert r.status == "NOT_MET" and cat(r, "Confirmed") == "FALSE"


def test_pending_lab_keeps_suspected_and_reports_confirmed_pending():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", lab_ns1="pending")
    assert r.classification == "Suspected" and r.pending_higher == ["Confirmed"]
    assert {"lab_ns1", "lab_pcr"} <= {m["key"] for m in r.missing_info}


def test_all_labs_negative_stays_suspected_with_no_pending():
    labs = {k: "negative" for k in ["lab_ns1", "lab_igm_seroconversion", "lab_igg_seroconversion", "lab_pcr",
                                    "lab_virus_isolation", "lab_antigen_tissue_postmortem", "lab_single_serum_igm_igg"]}
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", **labs)
    assert r.classification == "Suspected" and cat(r, "Confirmed") == "FALSE" and r.pending_higher == []


def test_single_serum_only_flags_highly_suggestive_warning():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", lab_single_serum_igm_igg="positive")
    assert r.classification == "Confirmed"
    assert any("highly suggestive" in w for w in r.warnings)


def test_no_warning_when_another_lab_also_positive():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes",
            lab_single_serum_igm_igg="positive", lab_ns1="positive")
    assert not any("highly suggestive" in w for w in r.warnings)


# ---- epidemiology and contradictions ----------------------------------
def test_missing_epidemiological_info_never_blocks_dengue():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", lab_ns1="positive")
    assert r.classification == "Confirmed"
    assert r.missing_info == []
    assert [k["key"] for k in r.criteria_by_domain["epidemiological"]["UNKNOWN"]] == ["epi_travel_dengue_area_2w"]


def test_contradictory_lab_results_flagged_not_silently_resolved():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", lab_ns1=["positive", "negative"])
    assert r.conflicts == ["lab_ns1"] and r.classification == "Suspected"
    assert any("Contradictory" in w for w in r.warnings)


def test_repeat_results_without_conflict_use_positive():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes", lab_ns1=["pending", "positive"])
    assert r.classification == "Confirmed" and not r.conflicts


# ---- categories not defined by MOH ------------------------------------
def test_dengue_has_no_probable_or_excluded_category():
    r = run(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes")
    assert [c.label for c in r.categories] == ["Suspected", "Confirmed"]
    assert r.not_defined == ["Probable", "Excluded"]


# ---- warning signs and severity ---------------------------------------
BASE = dict(fever_high_grade="yes", sym_headache="yes", sym_myalgia="yes")


def test_warning_sign_grading_and_note():
    r = run(**BASE, ws_abdominal_pain="yes")
    assert r.severity == "Dengue with warning signs"
    assert any("strict observation" in n for n in r.severity_notes)


def test_haematocrit_platelet_warning_sign_is_laboratory_based():
    r = run(**BASE, ws_haematocrit_rise_platelet_fall="yes")
    assert r.severity == "Dengue with warning signs"
    assert any(k["key"] == "ws_haematocrit_rise_platelet_fall" for k in r.criteria_by_domain["laboratory"]["TRUE"])


@pytest.mark.parametrize("sev", ["sev_dss", "sev_fluid_resp_distress", "sev_severe_bleeding",
                                 "sev_liver_ast_alt_gt1000", "sev_cns_impaired_consciousness", "sev_organ_failure"])
def test_each_severe_criterion_gives_severe_and_renotify_note(sev):
    r = run(**BASE, ws_abdominal_pain="yes", **{sev: "yes"})
    assert r.severity == "Severe dengue"
    assert any("re-notified" in n for n in r.severity_notes)


def test_without_warning_signs_needs_1_2i_and_all_signs_absent():
    ws = ["ws_abdominal_pain", "ws_persistent_vomiting_diarrhoea", "ws_fluid_accumulation", "ws_mucosal_bleeding",
          "ws_lethargy_restlessness", "ws_liver_enlargement_gt2cm", "ws_tender_liver", "ws_haematocrit_rise_platelet_fall"]
    sev = ["sev_dss", "sev_fluid_resp_distress", "sev_severe_bleeding", "sev_liver_ast_alt_gt1000",
           "sev_cns_impaired_consciousness", "sev_organ_failure"]
    base = dict(fever_any="yes", nausea_vomiting="yes", sym_rash="yes")
    r = run(**base, **{k: "no" for k in ws + sev})
    assert r.severity == "Dengue without warning signs"
    r2 = run(**base)                       # warning signs not yet assessed
    assert r2.severity is None and r2.severity_status == "UNDETERMINED"


# ---- surveillance and notification ------------------------------------
def test_notification_requirements_from_moh():
    s = run(**BASE).surveillance
    assert s["type"] == "mandatory_act342"
    assert "24 hours" in s["notify_within"]
    assert any("District Health Office" in x for x in s["special_aspects"])


def test_disclaimer_and_not_official_notification():
    r = run(**BASE)
    assert "not an official notification" in r.disclaimer
