from core import HybridIndex, ask, chunk_text, load_log
from sample_data import PAGES

def test_cited_answer():
    r=ask(HybridIndex(chunk_text("sample.pdf",PAGES)),"On which port does the gateway listen?")
    assert not r.abstained
    assert r.citations[0].location=="page 1"

def test_abstains_out_of_scope():
    r=ask(HybridIndex(chunk_text("sample.pdf",PAGES)),"How do I bake a chocolate cake?")
    assert r.abstained and r.citations==[]

def test_log_line_citations():
    chunks=load_log("app.log",b"INFO start\nERROR E_CONN_RESET upstream closed\nINFO retry\n")
    r=ask(HybridIndex(chunks),"What does E_CONN_RESET mean?")
    assert r.citations and "lines" in r.citations[0].location

def test_empty_index_abstains():
    r=ask(HybridIndex([]),"anything?")
    assert r.abstained

def test_edge_case_logging(tmp_path=None):
    import os, json
    os.environ["EDGE_CASE_LOG"]="/tmp/test_edge_cases.jsonl"
    ask(HybridIndex(chunk_text("sample.pdf",PAGES)),"How do I bake a chocolate cake?")
    rows=open("/tmp/test_edge_cases.jsonl").read().strip().splitlines()
    assert json.loads(rows[-1])["reason"]=="low_confidence_abstention"
