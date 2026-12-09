"""Command-line prompts for InfectioCheck MY.

Run from the project folder:   python cli_assess.py
Answer each question with: y (yes), n (no) or press Enter (unknown / pending).
Use synthetic patient data only. This is not a diagnosis or an official MOH notification.
"""
from engine.classifier import classify
from engine.loader import load_disease


def ask(prompt, options="y/n/Enter=unknown"):
    """Keep asking until the answer is valid. Returns 'yes', 'no' or None (unknown)."""
    while True:
        raw = input(f"  {prompt} [{options}]: ").strip().lower()
        if raw in ("y", "yes", "p", "pos", "positive"):
            return "yes"
        if raw in ("n", "no", "neg", "negative"):
            return "no"
        if raw == "":
            return None
        print("    Please type y, n, or press Enter.")


def main():
    disease = load_disease("dengue_fever")
    print("=" * 60)
    print("InfectioCheck MY - command-line assessment:", disease["name"])
    print("SYNTHETIC DATA ONLY. Not a diagnosis. Not an MOH notification.")
    print("=" * 60)

    patient_id = input("Synthetic patient ID (e.g. SYN-0001): ").strip() or "SYN-0001"

    answers = {}
    section = None
    order = {"clinical": 0, "laboratory": 1, "epidemiological": 2}
    for c in sorted(disease["criteria"], key=lambda c: order[c["domain"]]):
        if c["domain"] != section:
            section = c["domain"]
            print(f"\n--- {section.upper()} ---")
        if c["input_type"] == "lab":
            value = ask(c["label"], "p=positive/n=negative/Enter=pending")
        else:
            value = ask(c["label"])
        if value is not None:
            answers[c["key"]] = value

    r = classify(disease, answers)
    print("\n" + "=" * 60)
    print("Patient:", patient_id)
    print("Classification:", r.classification)
    if r.severity:
        print("Severity grade:", r.severity)
    if r.pending_higher:
        print("Higher category possible:", ", ".join(r.pending_higher))
    for w in r.warnings:
        print("WARNING:", w)
    if r.missing_info:
        print("\nMissing information that could change the result:")
        for m in r.missing_info:
            print("  -", m["label"])
    print("\nNotification (MOH text):", r.surveillance["notify_within"])
    print("\n" + r.disclaimer)


if __name__ == "__main__":
    main()
