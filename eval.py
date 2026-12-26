from pathlib import Path
from core import HybridIndex, ask, chunk_text, load_log
from sample_data import PAGES, CASES

def main():
    index=HybridIndex(chunk_text("sample-manual.pdf",PAGES))
    rows=[]; cited=refused=0; answerable=traps=0; total_ms=0
    for q,expected,is_trap in CASES:
        r=ask(index,q); total_ms+=r.latency_ms
        if is_trap:
            traps+=1; ok=r.abstained; refused+=ok
            rows.append((q,"REFUSE","refused" if r.abstained else "answered",ok,r.latency_ms))
        else:
            answerable+=1
            locs=[c.location for c in r.citations]
            ok=expected in locs and not r.abstained; cited+=ok
            rows.append((q,expected,", ".join(locs) or "none",ok,r.latency_ms))
    print("| Question | Expected | Got | Pass | Latency ms |")
    print("|---|---|---|---|---:|")
    for q,e,g,ok,ms in rows:
        print(f"| {q} | {e} | {g} | {'yes' if ok else 'NO'} | {ms} |")
    print()
    print("| Metric | Result |")
    print("|---|---|")
    print(f"| Citation Accuracy | {cited}/{answerable} = {cited/answerable:.0%} |")
    print(f"| Refusal Accuracy | {refused}/{traps} = {refused/traps:.0%} |")
    print(f"| Avg Latency | {total_ms/len(CASES):.1f} ms |")
    log_path=Path("sample_docs/sample.log")
    if log_path.exists():
        log_index=HybridIndex(load_log("sample.log",log_path.read_bytes()))
        log_cases=[("Which upstream closed the connection with E_CONN_RESET?","lines 1-10"),
                   ("What does E_TIMEOUT in notification service show?","lines 1-10"),
                   ("Why did authentication fail with E_AUTH_FAILED?","lines 1-10")]
        passed=0
        for q,expected in log_cases:
            r=ask(log_index,q)
            passed+= expected in [c.location for c in r.citations] and not r.abstained
        print(f"| Log Citation Accuracy | {passed}/{len(log_cases)} = {passed/len(log_cases):.0%} |")

if __name__=="__main__":
    main()
