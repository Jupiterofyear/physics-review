from html import escape

from physics_review.contracts.annotation import Annotation


class HtmlAnnotationRenderer:
    def render(self, source_text: str, annotations: list[Annotation]) -> str:
        details = "".join(self._details(item) for item in annotations)
        return (
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            "<title>Physics Review</title><style>body{font-family:system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem}"
            "pre{white-space:pre-wrap;background:#f7f7f7;padding:1rem}details{border-top:1px solid #ddd;padding:.75rem 0}</style>"
            "<main><h1>程序化形式化审核副本</h1>"
            f"<pre>{escape(source_text)}</pre><section><h2>审核标注</h2>{details}</section></main></html>"
        )

    @staticmethod
    def _details(annotation: Annotation) -> str:
        return (
            "<details>"
            f"<summary>{escape(annotation.logic_block_id)} · {escape(annotation.status)} · {escape(annotation.proposition_summary)}</summary>"
            f"<p>形式化版本：{escape(annotation.formalization_version_id)}</p>"
            f"<p>前提：{escape(', '.join(annotation.premise_refs) or '-')}；条件：{escape(', '.join(annotation.condition_refs) or '-')}</p>"
            f"<p>证据：{escape(', '.join(annotation.proof_evidence_ids) or '-')}；未解决问题：{escape(', '.join(annotation.unresolved_questions) or '-')}</p>"
            f"<p>详细记录：{escape(annotation.details_ref)}</p></details>"
        )
