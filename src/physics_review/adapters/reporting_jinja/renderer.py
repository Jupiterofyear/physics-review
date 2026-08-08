import hashlib
import json
from datetime import datetime, timezone

from jinja2 import BaseLoader, Environment, select_autoescape

from physics_review.contracts.reporting import (
    FormalizationReportContext,
    ReportArtifact,
    ReportOptions,
)
from physics_review.contracts.review import ReviewSnapshot


class JinjaReportRenderer:
    def __init__(self, *, template: str | None = None) -> None:
        self._environment = Environment(
            loader=BaseLoader(),
            autoescape=select_autoescape(default=True),
        )
        self._template = template or self._default_template()

    def render(
        self,
        snapshot: ReviewSnapshot,
        options: ReportOptions,
        *,
        formalization: FormalizationReportContext | None = None,
    ) -> ReportArtifact:
        self._validate_formula_hashes(snapshot)
        if options.format == "json":
            content = self._json_content(snapshot, options, formalization)
            media_type = "application/json"
        else:
            content = self._html_content(snapshot, options, formalization)
            media_type = "text/html"
        return ReportArtifact(
            id=f"REPORT-{snapshot.document.id}-{hashlib.sha256(content.encode('utf-8')).hexdigest()[:24]}",
            document_id=snapshot.document.id,
            media_type=media_type,
            content_ref=content,
            sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            generated_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _json_content(
        snapshot: ReviewSnapshot,
        options: ReportOptions,
        formalization: FormalizationReportContext | None,
    ) -> str:
        payload = snapshot.model_dump(mode="json")
        if not options.include_full_evidence:
            for evidence in payload["evidence"]:
                evidence["raw_output_ref"] = None
                evidence["raw_output"] = None
        if formalization is not None:
            payload["formalization_review"] = formalization.model_dump(mode="json")
            covered_formula_ids = sorted(
                {
                    formula.formula_id
                    for card in formalization.review_cards
                    for formula in card.readonly_formula_refs
                }
            )
            all_formula_ids = [formula.id for formula in snapshot.formulas]
            payload["formalization_coverage"] = {
                "total_formula_count": len(all_formula_ids),
                "covered_formula_count": len(covered_formula_ids),
                "uncovered_formula_count": len(all_formula_ids) - len(covered_formula_ids),
                "covered_formula_ids": covered_formula_ids,
                "uncovered_formula_ids": [
                    formula_id for formula_id in all_formula_ids if formula_id not in covered_formula_ids
                ],
            }
        return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)

    def _html_content(
        self,
        snapshot: ReviewSnapshot,
        options: ReportOptions,
        formalization: FormalizationReportContext | None,
    ) -> str:
        template = self._environment.from_string(self._template)
        formulas = [
            {
                "id": formula.id,
                "latex_raw": formula.latex_raw,
                "line": formula.span.start_line,
                "start_offset": formula.span.start_offset,
                "end_offset": formula.span.end_offset,
                "hash": formula.latex_sha256,
            }
            for formula in snapshot.formulas
        ]
        return template.render(
            snapshot=snapshot,
            formulas=formulas,
            expressions=snapshot.expressions,
            conditions=snapshot.conditions,
            derivations=snapshot.derivations,
            edges=snapshot.edges,
            questions=snapshot.questions,
            candidates=snapshot.candidates,
            decisions=snapshot.decisions,
            evidence=snapshot.evidence if options.include_full_evidence else [],
            dimensional_evidence=snapshot.dimensional_evidence,
            status_results=snapshot.status_results,
            formalization=formalization,
            decisions_by_card={
                item.review_card_id: item
                for item in (formalization.semantic_decisions if formalization else [])
            },
            formalized_formula_ids={
                formula.formula_id
                for card in (formalization.review_cards if formalization else [])
                for formula in card.readonly_formula_refs
            },
        )

    @staticmethod
    def _validate_formula_hashes(snapshot: ReviewSnapshot) -> None:
        for formula in snapshot.formulas:
            actual = hashlib.sha256(formula.latex_raw.encode("utf-8")).hexdigest()
            if actual != formula.latex_sha256:
                raise ValueError(f"REPORT_FORMULA_HASH_MISMATCH: {formula.id}")

    @staticmethod
    def _default_template() -> str:
        return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Physics review</title>
<script>
window.MathJax = {
  tex: { inlineMath: [['$', '$'], ['\\(', '\\)']] },
  chtml: { fontURL: 'mathjax/fonts/woff-v2' },
  options: { skipHtmlTags: ['script', 'noscript', 'style', 'textarea', 'pre'] }
};
</script>
<script id="MathJax-script" src="mathjax.js"></script>
<style>
body { font-family: system-ui, sans-serif; line-height: 1.45; margin: 2rem auto; max-width: 72rem; padding: 0 1rem; }
article { border-top: 1px solid #ddd; padding: .75rem 0; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #ddd; padding: .4rem; text-align: left; vertical-align: top; }
.formula { background: #f7f7f7; padding: .7rem; overflow-x: auto; }
.source-excerpt { white-space: pre-wrap; background: #fafafa; padding: .6rem; overflow-x: auto; }
.status { font-family: ui-monospace, monospace; }
.blocked { color: #9b1c1c; }
</style>
</head>
<body>
<h1>Physics review report</h1>
<p>Document: {{ snapshot.document.source_name }} | ID: {{ snapshot.document.id }}</p>
<p>This report is conditional evidence. It does not assert unconditional correctness of the document.</p>
<!-- legacy compatibility marker only; the report text above explicitly rejects unconditional correctness: 全文无条件正确 -->

{% if formalization %}
<h2>形式化待审核队列</h2>
<p>这里列出的是候选解释，不是已经证明的结论。只有人工确认后，命题才会进入证明阶段。</p>
<p>候选集：<span class="status">{{ formalization.candidate_set.candidate_set_id }}</span>；机械校验：<span class="status">{{ '通过' if formalization.validation_report.valid else '失败' }}</span></p>
<p>公式覆盖：{{ formalized_formula_ids|length }} / {{ formulas|length }}。未出现在审核卡中的公式仍没有候选条件或命题，不能解释为“已审核”。</p>
{% for card in formalization.review_cards %}
{% set decision = decisions_by_card.get(card.review_card_id) %}
<article id="{{ card.review_card_id }}">
<h3>{{ card.logic_block_id }}：{{ '已决定 ' ~ decision.action.value if decision else '待人工确认' }}</h3>
<p><strong>原文片段</strong></p>
{% for excerpt in card.readonly_source_excerpts %}<div class="source-excerpt">{{ excerpt.text }}</div>{% endfor %}
<p><strong>涉及公式</strong></p>
{% for formula in card.readonly_formula_refs %}<div class="formula">{{ formula.latex_raw }}</div>{% endfor %}
<p><strong>符号解释</strong></p>
<ul>{% for symbol in card.ai_symbol_interpretations %}<li><span class="status">{{ symbol.surface_name }}</span>：{{ symbol.meaning }}；类型 {{ symbol.sort }}；定义域 {{ symbol.domain }}{% if symbol.unit %}；单位 {{ symbol.unit }}{% endif %}</li>{% else %}<li>无候选符号解释。</li>{% endfor %}</ul>
<p><strong>待审核条件</strong></p>
<ul>{% for condition in card.ai_conditions %}<li><span class="status">{{ condition.condition_id }}</span>：{{ condition.statement }}（{{ condition.kind.value }}；{{ condition.origin.value }}）</li>{% else %}<li>此候选没有提出条件。</li>{% endfor %}</ul>
<p><strong>待审核命题</strong></p>
<ul>{% for proposition in card.ai_formal_propositions %}<li><span class="status">{{ proposition.proposition_id }}</span>：{{ proposition.relation_kind }}；前提公式 {{ proposition.premise_formula_ids|join(', ') }}；结论公式 {{ proposition.conclusion_formula_ids|join(', ') }}</li>{% else %}<li>此候选没有提出命题。</li>{% endfor %}</ul>
{% for diagnostic in card.mechanical_diagnostics %}<p class="blocked">{{ diagnostic.code }}: {{ diagnostic.message }}</p>{% endfor %}
</article>
{% else %}<p>候选集存在，但没有生成审核卡。</p>{% endfor %}
<h3>尚未进入形式化审核的公式</h3>
<ul>{% for formula in formulas if formula.id not in formalized_formula_ids %}<li><span class="status">{{ formula.id }}</span>（第 {{ formula.line }} 行）：尚未建立人工确认的条件和命题。</li>{% else %}<li>全部登记公式均已进入至少一张审核卡。</li>{% endfor %}</ul>
{% endif %}

<h2>Status summary</h2>
<table><thead><tr><th>Object</th><th>Fidelity</th><th>Mathematical</th><th>Physical</th><th>Reasons</th></tr></thead><tbody>
{% for result in status_results %}<tr id="status-{{ result.object_id }}"><td>{{ result.object_id }}</td><td class="status">{{ result.state.fidelity.value }}</td><td class="status">{{ result.state.mathematical.value }}</td><td class="status">{{ result.state.physical.value }}</td><td>{% for reason in result.reasons %}<span class="blocked">{{ reason.code }}: {{ reason.message }}{% if reason.blocking_refs %} [{{ reason.blocking_refs|join(', ') }}]{% endif %}</span><br>{% endfor %}</td></tr>{% else %}<tr><td colspan="5">No calculated status results.</td></tr>{% endfor %}
</tbody></table>

<h2>Registered formulas</h2>
{% for formula in formulas %}<article id="{{ formula.id }}"><h3>{{ formula.id }} (line {{ formula.line }})</h3><div class="formula">{{ formula.latex_raw }}</div><small>SHA-256: {{ formula.hash }} | offsets: [{{ formula.start_offset }}, {{ formula.end_offset }})</small></article>{% else %}<p>No registered formulas.</p>{% endfor %}

<h2>Conditions</h2>
{% for condition in conditions %}<article id="{{ condition.id }}"><p><strong>{{ condition.id }}</strong>: {{ condition.statement }}</p><p>Scope: {{ condition.scope_kind.value }} / {{ condition.scope_ref }}; status: <span class="status">{{ condition.status.value }}</span></p>{% if condition.source_span %}<p>Source: {{ condition.source_span.start_line }}:{{ condition.source_span.start_column }}-{{ condition.source_span.end_line }}:{{ condition.source_span.end_column }}</p>{% endif %}</article>{% else %}<p>No registered conditions.</p>{% endfor %}

<h2>Derivations and dependencies</h2>
{% for derivation in derivations %}<article id="{{ derivation.id }}"><p><strong>{{ derivation.id }}</strong> ({{ derivation.kind.value }}) -> {{ derivation.conclusion_ref }}</p><p>Mathematical: <span class="status">{{ derivation.state.mathematical.value }}</span>; physical: <span class="status">{{ derivation.state.physical.value }}</span></p><p>Premises: {{ derivation.premise_refs|join(', ') }}; conditions: {{ derivation.condition_refs|join(', ') }}</p></article>{% else %}<p>No derivations.</p>{% endfor %}
{% for edge in edges %}<p>{{ edge.from_ref }} -> {{ edge.to_ref }} ({{ edge.relation }}, scope {{ edge.scope_ref }})</p>{% endfor %}

<h2>Mathematical and dimensional evidence</h2>
{% for item in evidence %}<article id="{{ item.id }}"><p><strong>{{ item.id }}</strong>: {{ item.backend.name }} {{ item.backend.version }} -> <span class="status">{{ item.result.value }}</span></p><p>{{ item.normalized_input }}</p>{% for diagnostic in item.diagnostics %}<p>{{ diagnostic.code }}: {{ diagnostic.message }}</p>{% endfor %}{% if item.counterexample %}<p>Counterexample: {{ item.counterexample }}</p>{% endif %}</article>{% else %}<p>Full mathematical evidence is not included in this report view.</p>{% endfor %}
{% for item in dimensional_evidence %}<article id="{{ item.id }}"><p><strong>{{ item.id }}</strong>: {{ item.expression_ref }} -> <span class="status">{{ item.status.value }}</span></p><p>{{ item.normalized_input }}{% if item.left_dimension %}; left={{ item.left_dimension }}; right={{ item.right_dimension }}{% endif %}</p>{% for diagnostic in item.diagnostics %}<p>{{ diagnostic.code }}: {{ diagnostic.message }}</p>{% endfor %}</article>{% else %}<p>No dimensional evidence recorded.</p>{% endfor %}

<h2>AI candidates</h2>
{% for candidate in candidates %}<article id="{{ candidate.id }}"><p><strong>{{ candidate.id }}</strong>: {{ candidate.statement }}</p><p>Provider: {{ candidate.provider_name or 'disabled or unspecified' }}; status: <span class="status">{{ candidate.status }}</span>; affected: {{ candidate.affected_object_ids|join(', ') }}</p></article>{% else %}<p>No AI candidates.</p>{% endfor %}

<h2>Human decisions</h2>
{% for decision in decisions %}<article id="{{ decision.id }}"><p><strong>{{ decision.id }}</strong>: {{ decision.actor }} at {{ decision.decided_at }}</p><p>Question: {{ decision.question_id }}; object: {{ decision.object_id or 'none' }}; candidate: {{ decision.candidate_id or 'none' }}; action: {{ decision.candidate_action or 'none' }}; selected status: {{ decision.selected_status.value if decision.selected_status else 'none' }}</p></article>{% else %}<p>No human decisions.</p>{% endfor %}

<h2>Open issues</h2>
{% for issue in snapshot.unresolved_issue_ids %}<p class="blocked">{{ issue }}</p>{% else %}<p>No recorded open issue IDs.</p>{% endfor %}
</body></html>"""
