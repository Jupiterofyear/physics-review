import base64
import binascii
import hashlib
import importlib.util
import re
from datetime import datetime, timezone
from typing import Any

from physics_review.application.build_review import BuildReview
from physics_review.application.generate_candidates import GenerateCandidates
from physics_review.application.generate_report import GenerateReport
from physics_review.application.get_review_snapshot import GetReviewSnapshot
from physics_review.application.record_decision import RecordDecision
from physics_review.contracts.document import DocumentSource
from physics_review.contracts.formalization import FormalizationOptions, SemanticDecisionInput
from physics_review.contracts.reporting import ReportOptions
from physics_review.contracts.review import (
    CandidateDecisionRequest,
    CandidateRequest,
    DecisionRequest,
    RecalculateRequest,
    ReviewGraphAggregate,
    VerifyRequest,
)


def create_app(runtime: Any | None = None):
    try:
        from fastapi import FastAPI, HTTPException, Request
        from fastapi.responses import HTMLResponse, JSONResponse
    except ImportError as exc:
        raise RuntimeError(
            "FastAPI is not installed; install the web extra to enable the HTTP API"
        ) from exc

    if runtime is None:
        from physics_review.bootstrap import create_runtime

        runtime = create_runtime()

    app = FastAPI(title="physics-review")
    max_request_bytes = 8 * 1024 * 1024

    @app.middleware("http")
    async def request_size_limit(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                too_large = int(content_length) > max_request_bytes
            except ValueError:
                too_large = True
            if too_large:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "REQUEST_BODY_TOO_LARGE"},
                )
        received_bytes = 0
        too_large = False
        original_receive = request._receive

        async def limited_receive():
            nonlocal received_bytes, too_large
            message = await original_receive()
            if message.get("type") == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > max_request_bytes:
                    too_large = True
                    return {**message, "body": b"", "more_body": False}
            return message

        request._receive = limited_receive
        response = await call_next(request)
        if too_large:
            return JSONResponse(
                status_code=413,
                content={"detail": "REQUEST_BODY_TOO_LARGE"},
            )
        return response

    @app.get("/", response_class=HTMLResponse)
    def web_page():
        return HTMLResponse(content=_web_page())

    @app.get("/documents/{document_id}")
    def inspect_document(document_id: str):
        try:
            snapshot = GetReviewSnapshot(runtime.repository).execute(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return snapshot.model_dump(mode="json")

    @app.get("/documents/{document_id}/report", response_class=HTMLResponse)
    def render_report(document_id: str):
        try:
            artifact = GenerateReport(runtime.repository, runtime.renderer).execute(
                document_id,
                ReportOptions(format="html", locale="zh-CN", include_full_evidence=True),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return HTMLResponse(content=artifact.content_ref)

    @app.post("/documents/{document_id}/formalization-candidates")
    def formalization_candidates(document_id: str, payload: FormalizationOptions | None = None):
        try:
            candidate_set, report = runtime.create_formalization_candidates.execute(
                document_id,
                prompt_version=payload.prompt_version
                if payload is not None
                else "formalization-v2",
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        cards = runtime.create_review_cards.execute(document_id)
        return {
            "document_id": document_id,
            "candidate_set": candidate_set.model_dump(mode="json"),
            "validation_report": report.model_dump(mode="json"),
            "review_card_count": len(cards),
        }

    @app.get("/documents/{document_id}/formalization-candidates/current")
    def current_formalization_candidates(document_id: str):
        try:
            candidate_set, report = runtime.repository.get_current_formalization_candidate_set(
                document_id
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {
            "candidate_set": candidate_set.model_dump(mode="json"),
            "validation_report": report.model_dump(mode="json"),
        }

    @app.get("/documents/{document_id}/source-index")
    def source_index(document_id: str):
        try:
            value = runtime.repository.get_source_index(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return value.model_dump(mode="json")

    @app.get("/documents/{document_id}/review-cards")
    def review_cards(document_id: str):
        try:
            cards = runtime.repository.get_review_cards(document_id)
            if not cards:
                cards = runtime.create_review_cards.execute(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "document_id": document_id,
            "review_cards": [item.model_dump(mode="json") for item in cards],
        }

    @app.post("/documents/{document_id}/semantic-decisions")
    def semantic_decision(document_id: str, payload: SemanticDecisionInput):
        decision_id = (
            payload.decision_id
            or "DEC-"
            + hashlib.sha256(
                f"{document_id}:{payload.review_card_id}:{payload.candidate_content_hash}:{datetime.now(timezone.utc).isoformat()}".encode(
                    "utf-8"
                )
            ).hexdigest()
        )
        from physics_review.contracts.formalization import HumanSemanticDecision

        decision = HumanSemanticDecision(
            decision_id=decision_id,
            document_id=document_id,
            review_card_id=payload.review_card_id,
            candidate_content_hash=payload.candidate_content_hash,
            action=payload.action,
            patch=payload.patch,
            actor=payload.actor,
            decided_at=datetime.now(timezone.utc),
            supersedes_decision_id=payload.supersedes_decision_id,
        )
        try:
            saved = runtime.record_semantic_decision.execute(decision)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return saved.model_dump(mode="json")

    @app.post("/documents/{document_id}/confirmed-formalizations")
    def confirmed_formalization(document_id: str):
        try:
            value = runtime.confirm_formalization.execute(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return value.model_dump(mode="json")

    @app.post("/documents/{document_id}/proof-runs")
    def proof_runs(document_id: str):
        try:
            confirmed = runtime.repository.get_current_confirmed_formalization(document_id)
            tasks = runtime.repository.get_proof_tasks(
                document_id, confirmed.formalization_version_id
            )
            if not tasks:
                tasks = runtime.compile_proof_tasks.execute(document_id)
            evidence = runtime.run_proof_tasks.execute(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "document_id": document_id,
            "formalization_version_id": confirmed.formalization_version_id,
            "task_count": len(tasks),
            "evidence": [item.model_dump(mode="json") for item in evidence],
        }

    @app.get("/documents/{document_id}/annotated-copy")
    def annotated_copy(document_id: str):
        try:
            result = runtime.render_annotated_copy.execute(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "document_id": document_id,
            "artifact": result["artifact"].model_dump(mode="json"),
            "annotations": [item.model_dump(mode="json") for item in result["annotations"]],
            "reviewed_markdown": result["reviewed_markdown"],
            "reviewed_html": result["reviewed_html"],
            "formalization_json": result["formalization_json"],
            "manifest": result["manifest"],
        }

    @app.post("/documents/import")
    async def import_document(request: Request):
        from physics_review.application.import_document import ImportDocument

        content_type = request.headers.get("content-type", "")
        try:
            if content_type.startswith("multipart/form-data"):
                if importlib.util.find_spec("multipart") is not None:
                    form = await request.form()
                    upload: Any = form.get("file")
                    if upload is None or not hasattr(upload, "filename"):
                        raise ValueError("INGEST_FILE_REQUIRED")
                    filename = str(upload.filename or "")
                    content = await upload.read(4 * 1024 * 1024 + 1)
                else:
                    filename, content = await _read_single_multipart_file(request, content_type)
                if len(content) > 4 * 1024 * 1024:
                    raise ValueError("INGEST_FILE_TOO_LARGE: decoded Markdown exceeds 4 MiB")
                payload = DocumentSource(
                    source_name=filename,
                    content_base64=base64.b64encode(content).decode("ascii"),
                )
            else:
                payload = DocumentSource.model_validate(await request.json())
        except (ValueError, TypeError, binascii.Error) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        try:
            aggregate = ImportDocument(
                reader=runtime.reader,
                block_parser=runtime.block_parser,
                formula_extractor=runtime.formula_scanner,
                repository=runtime.repository,
            ).execute(payload)
        except (OSError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"document_id": aggregate.document.id, "formula_count": len(aggregate.formulas)}

    @app.put("/documents/{document_id}/review", deprecated=True)
    def build_review(document_id: str, payload: ReviewGraphAggregate):
        if payload.document_id != document_id:
            raise HTTPException(status_code=400, detail="GRAPH_DOCUMENT_MISMATCH")
        try:
            graph = BuildReview(runtime.graph, runtime.repository).execute(payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return graph.model_dump(mode="json")

    @app.post("/documents/{document_id}/verify")
    def verify_document(document_id: str, payload: VerifyRequest | None = None):
        try:
            return runtime.verify_review.execute(document_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/documents/{document_id}/recalculate")
    def recalculate(document_id: str, payload: RecalculateRequest):
        try:
            results = runtime.recalculate_review.execute(
                document_id,
                changed_object_ids=payload.changed_object_ids,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "document_id": document_id,
            "results": [item.model_dump(mode="json") for item in results],
        }

    @app.post("/documents/{document_id}/decisions", deprecated=True)
    def decide(document_id: str, payload: DecisionRequest):
        if payload.document_id != document_id:
            raise HTTPException(status_code=400, detail="DECISION_DOCUMENT_MISMATCH")
        try:
            decision = RecordDecision(
                runtime.repository,
                recalculate=runtime.recalculate_review,
            ).execute(
                question_id=payload.question_id,
                selected_option_ids=payload.selected_option_ids,
                actor=payload.actor,
                free_text=payload.free_text,
                supersedes_decision_id=payload.supersedes_decision_id,
                object_id=payload.object_id,
                selected_status=payload.selected_status,
                document_id=document_id,
                candidate_id=payload.candidate_id,
                candidate_action=payload.candidate_action,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return decision.model_dump(mode="json")

    @app.post("/documents/{document_id}/candidates", deprecated=True)
    def candidates(document_id: str, payload: CandidateRequest):
        if payload.document_id != document_id:
            raise HTTPException(status_code=400, detail="AI_DOCUMENT_MISMATCH")
        try:
            items = GenerateCandidates(runtime.candidate_provider, runtime.repository).execute(
                payload
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "document_id": document_id,
            "candidates": [item.model_dump(mode="json") for item in items],
        }

    @app.post("/documents/{document_id}/candidates/{candidate_id}/decision", deprecated=True)
    def decide_candidate(document_id: str, candidate_id: str, payload: CandidateDecisionRequest):
        if payload.document_id != document_id or payload.candidate_id != candidate_id:
            raise HTTPException(status_code=400, detail="DECISION_CANDIDATE_DOCUMENT_MISMATCH")
        try:
            decision = RecordDecision(runtime.repository).execute(
                question_id=payload.question_id,
                selected_option_ids=[payload.action],
                actor=payload.actor,
                free_text=payload.free_text,
                document_id=document_id,
                candidate_id=candidate_id,
                candidate_action=payload.action,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return decision.model_dump(mode="json")

    return app


def _web_page() -> str:
    return _formalization_web_page()


def _formalization_web_page() -> str:
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Physics Review</title>
<style>
body{font-family:system-ui,sans-serif;max-width:1100px;margin:0 auto;padding:24px;color:#1f2937;background:#f8fafc}
main{display:grid;gap:16px}.panel{background:#fff;border:1px solid #d8dee8;padding:16px;border-radius:6px}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}button{padding:7px 12px;border:1px solid #64748b;background:#f1f5f9;border-radius:4px;cursor:pointer}
input,textarea{box-sizing:border-box;padding:7px;border:1px solid #b6c0cc;border-radius:4px}textarea{width:100%;min-height:70px;font-family:ui-monospace,monospace}
pre{white-space:pre-wrap;overflow:auto;background:#f8fafc;padding:10px}.card{border-top:1px solid #d8dee8;padding:14px 0}.readonly{border-left:3px solid #94a3b8;padding-left:10px}.ai{border-left:3px solid #2563eb;padding-left:10px}.muted{color:#64748b}.error{color:#b91c1c}
</style></head><body><main>
<section class="panel"><h1>形式化审核队列</h1><form id="import-form" class="row"><input id="file" type="file" accept=".md,text/markdown" required><button>导入</button></form><p id="message" class="muted"></p></section>
<section class="panel"><div class="row"><label for="document-id">文档 ID</label><input id="document-id" size="48"><button id="load" type="button">载入</button><button id="formalize" type="button">请求形式化</button><button id="queue" type="button">审核队列</button><button id="confirm" type="button">确认</button><button id="prove" type="button">证明</button><button id="render" type="button">生成副本</button></div><h2 id="source-name"></h2><pre id="source" class="readonly"></pre><div id="cards"></div><pre id="artifact" hidden></pre></section>
<template id="graph-editor-compat" data-deprecated="true"></template>
</main><script>
const el=(id)=>document.getElementById(id), esc=(v)=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const path=(suffix='')=>'/documents/'+encodeURIComponent(el('document-id').value.trim())+suffix;
const msg=(value,error=false)=>{el('message').textContent=value;el('message').className=error?'error':'muted'};
async function json(url,options={}){const r=await fetch(url,options);let d={};try{d=await r.json()}catch{}if(!r.ok)throw new Error(d.detail||('HTTP '+r.status));return d}
function renderCards(items){el('cards').innerHTML=(items||[]).map(card=>'<article class="card"><h3>'+esc(card.logic_block_id)+'</h3><div class="readonly"><b>程序事实</b><pre>'+esc(JSON.stringify({source:card.readonly_source_excerpts,formulas:card.readonly_formula_refs},null,2))+'</pre></div><div class="ai"><b>AI 语义内容</b><pre>'+esc(JSON.stringify({logic:card.ai_logic_interpretation,symbols:card.ai_symbol_interpretations,conditions:card.ai_conditions,propositions:card.ai_formal_propositions},null,2))+'</pre><textarea data-patch="'+esc(card.review_card_id)+'" placeholder="仅填写 AI 字段补丁 JSON"></textarea><div class="row"><button data-decision="'+esc(card.review_card_id)+'" data-action="accept">接受</button><button data-decision="'+esc(card.review_card_id)+'" data-action="accept-with-patch">接受补丁</button><button data-decision="'+esc(card.review_card_id)+'" data-action="reject-for-retranslation">退回重译</button></div></div></article>').join('')||'<p class="muted">当前没有待审核逻辑块。</p>'}
async function load(){try{const id=el('document-id').value.trim();if(!id)return;const d=await json('/documents/'+encodeURIComponent(id));el('source-name').textContent=d.document.source_name+' ('+d.document.id+')';el('source').textContent=d.document.normalized_text||'';await queue()}catch(e){msg(e.message,true)}}
async function queue(){try{const d=await json(path('/review-cards'));renderCards(d.review_cards)}catch(e){msg(e.message,true)}}
el('import-form').addEventListener('submit',async(e)=>{e.preventDefault();try{const f=el('file').files[0],body=new FormData();body.append('file',f);const d=await json('/documents/import',{method:'POST',body});el('document-id').value=d.document_id;await load();msg('已导入')}catch(x){msg(x.message,true)}});
el('load').addEventListener('click',load);el('queue').addEventListener('click',queue);
el('formalize').addEventListener('click',async()=>{try{const d=await json(path('/formalization-candidates'),{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({})});renderCards((await json(path('/review-cards'))).review_cards);msg('形式化候选已生成')}catch(e){msg(e.message,true)}});
el('confirm').addEventListener('click',async()=>{try{await json(path('/confirmed-formalizations'),{method:'POST'});msg('形式化版本已确认')}catch(e){msg(e.message,true)}});
el('prove').addEventListener('click',async()=>{try{const d=await json(path('/proof-runs'),{method:'POST'});msg('证明运行完成：'+d.task_count+' 个任务')}catch(e){msg(e.message,true)}});
el('render').addEventListener('click',async()=>{try{const d=await json(path('/annotated-copy'));el('artifact').hidden=false;el('artifact').textContent=d.reviewed_markdown;msg('已生成带标注原文副本')}catch(e){msg(e.message,true)}});
el('cards').addEventListener('click',async(e)=>{const b=e.target.closest('button[data-decision]');if(!b)return;try{const card=(await json(path('/review-cards'))).review_cards.find(x=>x.review_card_id===b.dataset.decision),field=document.querySelector('textarea[data-patch="'+CSS.escape(b.dataset.decision)+'"]'),raw=field.value.trim();let patch={};if(raw)patch=JSON.parse(raw);await json(path('/semantic-decisions'),{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({review_card_id:card.review_card_id,candidate_content_hash:card.candidate_content_hash,action:b.dataset.action,patch,actor:'web-reviewer'})});await queue();msg('语义决定已保存')}catch(x){msg(x.message,true)}});
</script></body></html>"""

    # Compatibility-only page retained below for historical clients.
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Physics Review</title>
<style>
body{font-family:system-ui,sans-serif;max-width:1180px;margin:0 auto;padding:24px;color:#202124;background:#fafafa}
main{display:grid;gap:16px}.panel{background:#fff;border:1px solid #d9dde3;padding:16px;border-radius:6px}
button{padding:7px 12px;border:1px solid #7b8794;background:#f4f6f8;border-radius:4px;cursor:pointer;margin:2px}
input,select,textarea{max-width:100%;box-sizing:border-box;padding:6px;border:1px solid #b8c0ca;border-radius:4px}
textarea{width:100%;font-family:ui-monospace,monospace}.field-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
pre{white-space:pre-wrap;overflow:auto;background:#f8fafc;padding:10px}.formula{padding:8px;background:#f1f3f5;margin:8px 0}
.states{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.state{border-left:4px solid #64748b;padding:8px;background:#f8fafc}
.blocked{color:#9f1239}.muted{color:#64748b}.candidate{border:1px solid #d9dde3;padding:8px;margin:8px 0}
.row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}@media(max-width:800px){.states,.field-grid{grid-template-columns:1fr}}
</style></head><body><main>
<section class="panel"><h1>Physics Review</h1>
<form id="import-form"><input id="file" type="file" accept=".md,text/markdown" required><button type="submit">导入 Markdown</button></form>
<p id="import-result" class="muted"></p></section>
<section class="panel"><div class="row"><label for="document-id">文档 ID</label><input id="document-id" size="42"><button id="load" type="button">查看</button><a id="report" hidden target="_blank">下载报告</a></div>
<p id="message" class="muted"></p><div id="document" hidden>
<h2 id="document-name"></h2><h3>原文</h3><pre id="source"></pre><h3>公式定位</h3><div id="formulas"></div>
<h3>三维状态</h3><div id="statuses" class="states"></div><h3>证据</h3><pre id="evidence"></pre></div></section>
<section id="workspace" class="panel" hidden><h2>人工审核工作区</h2>
<p class="muted">所有保存、验证和决定均通过审核 API；AI 候选保持 candidate，需人工决定后才形成审计记录。</p>
<h3>符号编辑</h3><form id="symbol-form" class="field-grid"><input id="symbol-name" placeholder="符号名" required><input id="symbol-type" placeholder="数学类型"><input id="symbol-domain" placeholder="定义域"><input id="symbol-unit" placeholder="单位"><button type="submit">加入符号</button></form>
<h3>条件编辑</h3><form id="condition-form"><div class="field-grid"><input id="condition-id" placeholder="条件 ID" required><input id="condition-statement" placeholder="条件陈述" required><select id="condition-kind"><option>mathematical</option><option>physical</option><option>model</option><option>approximation</option><option>unit</option></select><select id="condition-scope"><option>document</option><option>context</option><option>section</option><option>branch</option><option>step</option></select></div><div class="field-grid"><input id="condition-scope-ref" value="document" placeholder="作用域 ID"><input id="condition-formal" placeholder="形式表达式"><select id="condition-status"><option>unverified</option><option>verified</option><option>incomplete</option><option>refuted</option></select><button type="submit">加入条件</button></div></form>
<h3>审核图 JSON</h3><textarea id="graph-editor" rows="18" spellcheck="false"></textarea><div class="row"><button id="save-graph" type="button">保存审核图</button><button id="verify" type="button">验证</button><input id="changed" placeholder="局部重算对象 ID，逗号分隔"><button id="recalculate" type="button">局部重算</button></div>
<h3>人工决定</h3><form id="decision-form" class="field-grid"><input id="decision-question" value="manual-review" placeholder="问题 ID"><input id="decision-object" placeholder="对象 ID"><input id="decision-options" placeholder="选项 ID，逗号分隔"><select id="decision-status"><option value="">不修改状态</option><option>verified</option><option>refuted</option><option>incomplete</option><option>unverified</option></select><input id="decision-actor" value="web-reviewer" placeholder="审核人"><input id="decision-note" placeholder="人工说明"><button type="submit">记录人工决定</button></form>
<h3>AI 候选审阅</h3><div class="row"><input id="candidate-actor" value="web-reviewer" placeholder="审核人"><button id="generate-candidates" type="button">生成 DeepSeek 候选</button></div><div id="candidates"></div>
</section></main><script>
const el=(id)=>document.getElementById(id);
let current=null;
const esc=(value)=>String(value??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const apiPath=(id,suffix='')=>'/documents/'+encodeURIComponent(id)+suffix;
function showMessage(value,error=false){el('message').textContent=value;el('message').className=error?'blocked':'muted'}
async function requestJson(url,options={}){const response=await fetch(url,options);let data={};try{data=await response.json()}catch{}if(!response.ok)throw new Error(data.detail||('HTTP '+response.status));return data}
function graphFromSnapshot(data){return {document_id:data.document.id,conditions:data.conditions||[],derivations:data.derivations||[],conclusion_ids:data.conclusion_ids||[],edges:data.edges||[],questions:data.questions||[],unresolved_issue_ids:data.unresolved_issue_ids||[],expressions:data.expressions||[],symbol_declarations:data.symbol_declarations||[],scope_parents:data.scope_parents||{document:null},status_results:data.status_results||[],run_metadata:data.run_metadata||null}}
function setGraph(graph){el('graph-editor').value=JSON.stringify(graph,null,2)}
function renderStatuses(items){return (items||[]).map(item=>'<div class="state"><b>'+esc(item.object_id)+'</b><br>fidelity: '+esc(item.state.fidelity)+'<br>mathematical: '+esc(item.state.mathematical)+'<br>physical: '+esc(item.state.physical)+(item.reasons||[]).map(reason=>'<p class="blocked">'+esc(reason.code)+': '+esc(reason.message)+'</p>').join('')+'</div>').join('')||'<p class="muted">尚无状态结果。</p>'}
function renderFormulas(items){return (items||[]).map(item=>'<div class="formula" id="'+esc(item.id)+'"><b>'+esc(item.id)+'</b> <a href="#'+esc(item.id)+'">定位</a><br><code>'+esc(item.latex_raw)+'</code><br><small>SHA-256 '+esc(item.latex_sha256)+'; '+esc(item.span.start_line)+':'+esc(item.span.start_column)+'-'+esc(item.span.end_line)+':'+esc(item.span.end_column)+'</small></div>').join('')||'<p class="muted">没有登记公式。</p>'}
function renderCandidates(items){el('candidates').innerHTML=(items||[]).map(item=>'<article class="candidate"><b>'+esc(item.id)+'</b>: '+esc(item.statement)+'<br><small>状态: '+esc(item.status)+'; 影响对象: '+esc((item.affected_object_ids||[]).join(', '))+'</small><br><button data-candidate="'+esc(item.id)+'" data-action="accept">人工采纳候选</button><button data-candidate="'+esc(item.id)+'" data-action="reject">人工拒绝候选</button></article>').join('')||'<p class="muted">没有候选。</p>'}
function renderSnapshot(data){current=data;el('document').hidden=false;el('workspace').hidden=false;el('document-name').textContent=data.document.source_name+' ('+data.document.id+')';el('source').textContent=data.document.normalized_text||'原文快照未在当前存储结果中返回。';el('formulas').innerHTML=renderFormulas(data.formulas);el('statuses').innerHTML=renderStatuses(data.status_results);el('evidence').textContent=JSON.stringify({mathematical:data.evidence||[],dimensional:data.dimensional_evidence||[],decisions:data.decisions||[]},null,2);el('report').hidden=false;el('report').href=apiPath(data.document.id,'/report');setGraph(graphFromSnapshot(data));renderCandidates(data.candidates)}
async function loadDocument(){const id=el('document-id').value.trim();if(!id)return;try{renderSnapshot(await requestJson(apiPath(id)))}catch(error){el('document').hidden=true;el('workspace').hidden=true;showMessage(error.message,true)}}
el('import-form').addEventListener('submit',async(event)=>{event.preventDefault();const file=el('file').files[0];if(!file)return;const body=new FormData();body.append('file',file);try{const data=await requestJson('/documents/import',{method:'POST',body});el('document-id').value=data.document_id;el('import-result').textContent='已导入 '+data.document_id;await loadDocument()}catch(error){el('import-result').textContent=error.message}});
el('load').addEventListener('click',loadDocument);
el('symbol-form').addEventListener('submit',(event)=>{event.preventDefault();try{const graph=JSON.parse(el('graph-editor').value);graph.symbol_declarations=[...(graph.symbol_declarations||[]),{name:el('symbol-name').value,mathematical_type:el('symbol-type').value||null,domain:el('symbol-domain').value||null,unit:el('symbol-unit').value||null}];setGraph(graph);event.target.reset()}catch(error){showMessage(error.message,true)}});
el('condition-form').addEventListener('submit',(event)=>{event.preventDefault();try{const graph=JSON.parse(el('graph-editor').value);graph.conditions=[...(graph.conditions||[]),{id:el('condition-id').value,statement:el('condition-statement').value,formal_expression:el('condition-formal').value||null,formal_language:el('condition-formal').value?'sympy-text-v1':null,kind:el('condition-kind').value,scope_kind:el('condition-scope').value,scope_ref:el('condition-scope-ref').value||'document',source_span:null,supports:[],evidence_ids:[],status:el('condition-status').value}];setGraph(graph);event.target.reset();el('condition-scope-ref').value='document'}catch(error){showMessage(error.message,true)}});
el('save-graph').addEventListener('click',async()=>{if(!current)return;try{const graph=JSON.parse(el('graph-editor').value);await requestJson(apiPath(current.document.id,'/review'),{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify(graph)});showMessage('审核图已保存');await loadDocument()}catch(error){showMessage(error.message,true)}});
el('verify').addEventListener('click',async()=>{if(!current)return;try{const data=await requestJson(apiPath(current.document.id,'/verify'),{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({force:false})});showMessage('验证完成');await loadDocument();el('evidence').textContent=JSON.stringify(data,null,2)}catch(error){showMessage(error.message,true)}});
el('recalculate').addEventListener('click',async()=>{if(!current)return;try{const changed=el('changed').value.split(',').map(value=>value.trim()).filter(Boolean);const data=await requestJson(apiPath(current.document.id,'/recalculate'),{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({changed_object_ids:changed})});showMessage('局部重算完成');await loadDocument();el('evidence').textContent=JSON.stringify(data,null,2)}catch(error){showMessage(error.message,true)}});
el('decision-form').addEventListener('submit',async(event)=>{event.preventDefault();if(!current)return;try{const selectedStatus=el('decision-status').value||null;await requestJson(apiPath(current.document.id,'/decisions'),{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({document_id:current.document.id,question_id:el('decision-question').value,selected_option_ids:el('decision-options').value.split(',').map(value=>value.trim()).filter(Boolean),actor:el('decision-actor').value,free_text:el('decision-note').value||null,object_id:el('decision-object').value||null,selected_status:selectedStatus})});showMessage('人工决定已记录');await loadDocument()}catch(error){showMessage(error.message,true)}});
el('generate-candidates').addEventListener('click',async()=>{if(!current)return;try{const data=await requestJson(apiPath(current.document.id,'/candidates'),{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({document_id:current.document.id,excerpts:[],formula_records:current.formulas||[],known_conditions:current.conditions||[],known_object_ids:[...(current.formulas||[]),...(current.conditions||[]),...(current.derivations||[])].map(item=>item.id),requested_kinds:['condition','dependency','structure','ambiguity','missing-effect'],prompt_version:'web-v1'})});showMessage('候选已生成，等待人工审阅');renderCandidates(data.candidates)}catch(error){showMessage(error.message,true)}});
el('candidates').addEventListener('click',async(event)=>{const button=event.target.closest('button[data-candidate]');if(!button||!current)return;try{await requestJson(apiPath(current.document.id,'/candidates/'+encodeURIComponent(button.dataset.candidate)+'/decision'),{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({document_id:current.document.id,candidate_id:button.dataset.candidate,action:button.dataset.action,actor:el('candidate-actor').value,free_text:'Web 人工审阅'})});showMessage('候选人工决定已记录');await loadDocument()}catch(error){showMessage(error.message,true)}});
</script></body></html>"""


async def _read_single_multipart_file(request: Any, content_type: str) -> tuple[str, bytes]:
    """Parse the one-file form used by the minimal page without extra dependencies."""
    match = re.search(r"boundary=(?:\"([^\"]+)\"|([^;]+))", content_type)
    if match is None:
        raise ValueError("INGEST_MULTIPART_BOUNDARY_REQUIRED")
    boundary = (match.group(1) or match.group(2)).encode("ascii")
    body = await request.body()
    marker = b"--" + boundary
    for part in body.split(marker):
        if b' name="file"' not in part:
            continue
        header_end = part.find(b"\r\n\r\n")
        if header_end < 0:
            continue
        headers = part[:header_end].decode("latin-1")
        filename_match = re.search(r'filename="([^"]*)"', headers)
        if filename_match is None:
            raise ValueError("INGEST_FILE_REQUIRED")
        content = part[header_end + 4 :]
        if content.endswith(b"\r\n"):
            content = content[:-2]
        filename = filename_match.group(1)
        try:
            filename = filename.encode("latin-1").decode("utf-8")
        except UnicodeDecodeError:
            pass
        return filename, content
    raise ValueError("INGEST_FILE_REQUIRED")
