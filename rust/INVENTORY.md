## examples/phase1_demo.py

Run TAGAN Phase 1 Creative QA from the command line.

```text
3 from __future__ import annotations
5 import argparse
6 import json
8 from tagan import analyze_creative
11 def main() -> None:
12 argparse.ArgumentParser
13 parser.add_argument
14 parser.add_argument
15 parser.add_argument
20 parser.parse_args
22 analyze_creative
27 print json.dumps(report, indent=2)
27 json.dumps
31 main
```

## tagan/__init__.py

TAGAN public API.

```text
3 from tagan.client import TAGAN
4 from tagan.core.analyzer import analyze_creative
7 def fix_creative(*args, **kwargs
10 from tagan.auto_fix.engine import fix_creative as _fix_creative
12 _fix_creative
15 def fix(*args, **kwargs
18 fix_creative
```

## tagan/auto_fix/__init__.py

TAGAN Phase 4 Auto-Fix Engine.

```text
3 from tagan.auto_fix.engine import AutoFixEngine, fix_creative
4 from tagan.auto_fix.planner import AutoFixPlanner
```

## tagan/auto_fix/engine.py

Phase 4 Auto-Fix Engine orchestration.

```text
3 from __future__ import annotations
5 import json
6 from pathlib import Path
7 from typing import Any
9 from PIL import Image
11 from tagan.auto_fix.policy_auto_fix import PolicyAutoFix
12 from tagan.auto_fix.layout import rect_from_bbox
13 from tagan.auto_fix.output import OutputGenerator
14 from tagan.auto_fix.planner import AutoFixPlanner
15 from tagan.auto_fix.schemas import AppliedFix, AutoFixResult, PlannedFix
16 from tagan.auto_fix.text_reinsertion import SmartTextReinsertion
17 from tagan.auto_fix.text_removal import SmartTextRemoval
18 from tagan.auto_fix.text_repair import TextRepairEngine
19 from tagan.core.analyzer import analyze_creative
20 from tagan.schemas.report_schema import RuntimeMetadata
21 from tagan.utils.image_loader import load_image
22 from tagan.vlm.unified_report import build_unified_report
28 def __init__(self, *, planner: AutoFixPlanner | None=None, policy_auto_fix: PolicyAutoFix | None=None, text_repair: TextRepairEngine | None=None, text_removal: SmartTextRemoval | None=None, text_reinsertion: SmartTextReinsertion | None=None, output_generator: OutputGenerator | None=None) -> None:
38 AutoFixPlanner
39 PolicyAutoFix
40 TextRepairEngine
41 SmartTextRemoval
42 SmartTextReinsertion
43 OutputGenerator
45 def fix(self, *, image: str, prompt: str, rules_path: str | None=None, output_path: str | None=None, enable_vlm_fallback: bool=True, vlm_adapter: str | None=None, real_vlm_enabled: bool | None=False, model_cache_dir: str | None=None, runtime_metadata: RuntimeMetadata | None=None) -> AutoFixResult:
58 load_image
59 analyze_creative
60 str
70 self._vlm_analysis
71 str
78 _load_content_rules_json
79 self.planner.create_plan
84 self.policy_auto_fix.normalize
85 self.text_repair.repair
87 Image.open
88 source.convert('RGB').copy
88 source.convert
90 self.text_removal.remove
91 _occupied_rects
93 self.text_reinsertion.insert
95 Path(output_path).expanduser().resolve
95 _default_output_path
95 Path(output_path).expanduser
95 Path
96 fixed_path.parent.mkdir
97 reinsertion.image.save
98 _merge_applied
100 analyze_creative
101 str
111 build_unified_report
116 min
116 _applied_confidence
117 self.output_generator.build
123 str
127 def _vlm_analysis(self, *, image_path: str, prompt: str, enabled: bool, adapter: str | None, real_vlm_enabled: bool | None, model_cache_dir: str | None) -> dict[str, Any] | None:
139 from tagan.vlm.vlm_manager import VLMManager
141 VLMManager
147 manager.analyze
150 def fix_creative(image: str, prompt: str, rules_path: str | None=None, *, output_path: str | None=None, enable_vlm_fallback: bool=True, vlm_adapter: str | None=None, real_vlm_enabled: bool | None=False, model_cache_dir: str | None=None, runtime_metadata: RuntimeMetadata | None=None) -> AutoFixResult:
164 AutoFixEngine().fix
164 AutoFixEngine
177 def _default_output_path(image_path: Path) -> Path:
178 Path.cwd
181 def _load_content_rules_json(path: str | None) -> dict[str, Any] | None:
184 Path(path).expanduser().resolve
184 Path(path).expanduser
184 Path
185 rules_path.open
186 json.load
187 isinstance
190 def _occupied_rects(original_report: dict[str, Any], removed_fixes: list[PlannedFix]) -> list[tuple[int, int, int, int]]:
191 str
191 fix.get('evidence', {}).get
191 fix.get('evidence', {}).get
191 fix.get
191 fix.get
193 original_report.get
194 str
194 entry.get
196 rect_from_bbox
196 entry.get
198 occupied.append
202 def _merge_applied(removals: list[AppliedFix], insertions: list[AppliedFix]) -> list[AppliedFix]:
203 list
211 merged.append
215 def _applied_confidence(fixes: list[AppliedFix]) -> float:
218 round
218 sum
218 len
```

## tagan/auto_fix/helpers.py

Shared helper functions for Phase 4 auto-fix modules.

```text
3 from __future__ import annotations
5 from typing import Any
7 from tagan.auto_fix.schemas import PlannedFix
10 def source_text_from_fix(fix: PlannedFix | dict[str, Any]) -> str:
13 dict
13 fix.get
14 evidence.get
14 evidence.get
15 isinstance
16 str
17 str
20 def first_disclaimer(content_rules: dict[str, Any] | None) -> str:
23 (content_rules or {}).get
23 (content_rules or {}).get
24 isinstance
25 values.strip
26 isinstance
28 isinstance
29 str(first.get('text') or '').strip
29 str
29 first.get
30 str(first).strip
30 str
```

## tagan/auto_fix/layout.py

Layout optimization helpers for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass
7 from PIL import ImageFont
10 dataclass
25 def placement(self, *, text: str, image_size: tuple[int, int], existing_rects: list[tuple[int, int, int, int]], preferred_rect: tuple[int, int, int, int] | None=None, is_disclaimer: bool=False) -> tuple[int, int, int, int]:
36 _fit_rect
37 _overlaps_any
40 int
41 int
43 int
43 int
43 int
45 int
45 int
45 int
45 int
48 _centered_rect
49 _fit_rect
50 _overlaps_any
52 _fit_rect
52 _centered_rect
54 def font_size_for(self, text: str, rect: tuple[int, int, int, int], *, disclaimer: bool=False) -> int:
56 max
57 max
58 int
59 max
59 min
61 load_font
62 font.getbbox
66 max
69 def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
72 ImageFont.truetype
75 ImageFont.load_default
78 def rect_from_bbox(bbox: list[list[float]] | None) -> tuple[int, int, int, int] | None:
79 len
81 float
81 len
82 float
82 len
85 int
85 int
85 int
85 int
85 min
85 min
85 max
85 max
89 def rect_to_bbox(rect: tuple[int, int, int, int]) -> list[list[float]]:
91 float
91 float
91 float
91 float
91 float
91 float
91 float
91 float
94 def _centered_rect(cx: int, cy: int, width: int, height: int) -> tuple[int, int, int, int]:
98 def _fit_rect(rect: tuple[int, int, int, int], image_size: tuple[int, int]) -> tuple[int, int, int, int]:
103 max
103 min
104 max
104 min
105 min
105 min
108 def _overlaps_any(rect: tuple[int, int, int, int], existing: list[tuple[int, int, int, int]], margin: int) -> bool:
111 any
111 _overlaps
114 def _overlaps(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
```

## tagan/auto_fix/output.py

Output generation for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 from typing import Any
7 from tagan.auto_fix.schemas import AppliedFix, AutoFixResult
13 def build(self, *, original_report: dict[str, Any], fixed_report: dict[str, Any], issues_found: list[dict[str, Any]], fixes_applied: list[AppliedFix], confidence: float, fixed_image: str, unified_report: dict[str, Any]) -> AutoFixResult:
24 _score
25 _score
31 round
38 _issue_resolution_rate
39 round
45 def _score(report: dict[str, Any]) -> int:
46 report.get
48 int
48 scores.get
51 report.get
52 isinstance
54 int
54 policy.get
57 round
60 def _issue_resolution_rate(original_report: dict[str, Any], fixed_report: dict[str, Any]) -> float:
61 _issue_count
64 max
64 _issue_count
65 round
68 def _issue_count(report: dict[str, Any]) -> int:
69 len
69 report.get
70 report.get
71 isinstance
72 len
72 policy.get
```

## tagan/auto_fix/planner.py

Auto-Fix Planner for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 from typing import Any
7 from tagan.auto_fix.schemas import FixCategory, FixPlan, PlannedFix
8 from tagan.auto_fix.text_utils import best_text_match, infer_prompt_copy, text_present
46 def create_plan(self, *, phase_1_report: dict[str, Any], vlm_analysis: dict[str, Any] | None=None, content_rules: dict[str, Any] | None=None) -> FixPlan:
53 str
53 phase_1_report.get
54 list
54 phase_1_report.get
55 str
55 entry.get
56 infer_prompt_copy
60 phase_1_report.get
61 found.append
62 self._phase_1_fix
64 plan.append
66 phase_1_report.get
67 isinstance
68 phase_2.get
69 found.append
70 self._phase_2_fix
72 plan.append
75 vlm_analysis.get
76 found.append
77 self._phase_3_fix
79 plan.append
82 text_present
83 plan.append
84 self._planned
98 self._dedupe_plan
103 _average_confidence
106 def _phase_1_fix(self, issue: dict[str, Any], target_text: list[str], visible_entries: list[dict[str, Any]]) -> PlannedFix | None:
112 str
112 issue.get
113 PHASE_1_CATEGORIES.get
116 dict
116 issue.get
117 _detected_text
118 str(evidence.get('expected_text') or '').strip
118 str
118 evidence.get
119 str(evidence.get('candidate_correction') or '').strip
119 str
119 evidence.get
120 _bbox_for_text
123 best_text_match
125 self._planned_from_issue
126 self._planned_from_issue
129 self._planned_from_issue
132 best_text_match
136 self._planned_from_issue
138 self._planned_from_issue
139 self._planned_from_issue
141 def _phase_2_fix(self, issue: dict[str, Any], content_rules: dict[str, Any] | None, visible_entries: list[dict[str, Any]]) -> PlannedFix | None:
147 str
147 issue.get
148 PHASE_2_CATEGORIES.get
151 dict
151 issue.get
152 _detected_text
153 _bbox_for_text
157 _required_disclaimer
157 str(evidence.get('required_text', '')).strip
157 str
157 evidence.get
158 self._planned_from_issue
160 _required_name
160 str(evidence.get('expected_name') or '').strip
160 str
160 evidence.get
161 self._planned_from_issue
162 issue_type.startswith
163 _offer_replacement
164 self._planned_from_issue
165 self._planned_from_issue
167 def _phase_3_fix(self, issue: dict[str, Any]) -> PlannedFix | None:
168 str
168 issue.get
169 PHASE_3_CATEGORIES.get
173 self._planned_from_issue
175 def _planned_from_issue(self, issue: dict[str, Any], category: FixCategory, action: str, replacement_text: str, bbox: list[list[float]] | None=None) -> PlannedFix:
183 dict
183 issue.get
184 str(evidence.get('expected_text') or replacement_text or '').strip
184 str
184 evidence.get
185 self._planned
188 str
188 issue.get
189 str
189 issue.get
190 str
190 issue.get
191 str
191 issue.get
195 _confidence_for_issue
199 def _planned(self, **kwargs: Any) -> PlannedFix:
207 round
207 float
208 dict
208 kwargs.get
211 kwargs.get
216 def _dedupe_plan(self, fixes: list[PlannedFix]) -> list[PlannedFix]:
217 set
220 sorted
220 priority.get
223 str
223 fix.get
224 str
224 fix.get
225 str
225 fix.get('evidence', {}).get
225 fix.get
229 seen.add
230 deduped.append
234 def _detected_text(evidence: dict[str, Any]) -> str:
235 evidence.get
235 evidence.get
236 isinstance
237 str
238 str(value).strip
238 str
241 def _bbox_for_text(text: str, entries: list[dict[str, Any]]) -> list[list[float]] | None:
245 entry.get
245 str(entry.get('text', '')).strip
245 str
245 entry.get
247 best_text_match
247 str
247 entry.get
250 entry.get
250 str(entry.get('text', '')).strip
250 str
250 entry.get
255 def _required_name(content_rules: dict[str, Any] | None) -> str:
258 str(content_rules.get('required_name') or '').strip
258 str
258 content_rules.get
261 def _required_disclaimer(content_rules: dict[str, Any] | None) -> str:
264 content_rules.get
264 content_rules.get
265 isinstance
266 disclaimers.strip
267 isinstance
269 isinstance
270 str(first.get('text') or '').strip
270 str
270 first.get
271 str(first).strip
271 str
275 def _offer_replacement(issue_type: str, evidence: dict[str, Any]) -> str:
277 str(evidence.get('expected_date') or evidence.get('candidate_date') or '').strip
277 str
277 evidence.get
277 evidence.get
279 str(evidence.get('expected_price') or evidence.get('candidate_price') or '').strip
279 str
279 evidence.get
279 evidence.get
283 def _confidence_for_issue(issue: dict[str, Any]) -> float:
284 str
284 issue.get
285 {'critical': 0.94, 'high': 0.9, 'medium': 0.82, 'low': 0.72}.get
288 def _average_confidence(plan: list[PlannedFix]) -> float:
291 round
291 sum
291 len
```

## tagan/auto_fix/policy_auto_fix.py

Content policy/rules auto-fix helpers for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 import re
6 from datetime import date
7 from typing import Any
9 from tagan.auto_fix.helpers import first_disclaimer, source_text_from_fix
10 from tagan.auto_fix.schemas import PlannedFix
43 def normalize(self, fixes: list[PlannedFix], content_rules: dict[str, Any] | None=None) -> list[PlannedFix]:
46 dict
48 str(copy.get('replacement_text', '')).strip
48 str
48 copy.get
50 str((content_rules or {}).get('required_name') or '').strip
50 str
50 (content_rules or {}).get
52 first_disclaimer
54 _normalize_date
54 source_text_from_fix
57 normalized.append
60 def _normalize_date(value: str) -> str:
61 date.today
62 re.search
65 MONTHS.get
65 match.group(1).lower
65 match.group
68 int
68 match.group
69 int
69 match.group
```

## tagan/auto_fix/schemas.py

Typed structures for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 from typing import Any, Literal, NotRequired, TypedDict
```

## tagan/auto_fix/text_reinsertion.py

Smart text reinsertion for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass, field
7 from PIL import Image, ImageDraw
9 from tagan.auto_fix.helpers import source_text_from_fix
10 from tagan.auto_fix.layout import LayoutOptimizer, load_font, rect_from_bbox, rect_to_bbox
11 from tagan.auto_fix.schemas import AppliedFix, PlannedFix
19 field
25 def __init__(self, layout: LayoutOptimizer | None=None) -> None:
26 LayoutOptimizer
28 def insert(self, image: Image.Image, fixes: list[PlannedFix], *, occupied: list[tuple[int, int, int, int]] | None=None) -> ReinsertionResult:
35 image.convert('RGB').copy
35 image.convert
36 ImageDraw.Draw
37 list
41 str(fix.get('replacement_text') or fix.get('target_text') or '').strip
41 str
41 fix.get
41 fix.get
44 rect_from_bbox
44 fix.get
46 self.layout.placement
53 self.layout.font_size_for
54 load_font
55 _contrast_color
57 sum
58 draw.text
59 occupied_rects.append
60 applied.append
64 source_text_from_fix
66 rect_to_bbox
71 ReinsertionResult
74 def _contrast_color(image: Image.Image, rect: tuple[int, int, int, int]) -> tuple[int, int, int]:
75 image.crop
76 crop.resize((1, 1)).getpixel
76 crop.resize
```

## tagan/auto_fix/text_removal.py

Smart text removal for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass, field
7 from PIL import Image, ImageDraw, ImageFilter
9 from tagan.auto_fix.helpers import source_text_from_fix
10 from tagan.auto_fix.layout import rect_from_bbox, rect_to_bbox
11 from tagan.auto_fix.schemas import AppliedFix, PlannedFix
19 field
25 def remove(self, image: Image.Image, fixes: list[PlannedFix]) -> RemovalResult:
26 image.convert('RGB').copy
26 image.convert
29 rect_from_bbox
29 fix.get
32 _pad_rect
33 _sample_border_color
34 ImageDraw.Draw
35 draw.rounded_rectangle
36 working.crop(padded).filter
36 ImageFilter.GaussianBlur
36 working.crop
37 working.paste
38 applied.append
42 source_text_from_fix
44 rect_to_bbox
46 _rect_area
49 RemovalResult
52 def _pad_rect(rect: tuple[int, int, int, int], size: tuple[int, int], padding: int) -> tuple[int, int, int, int]:
56 max
57 max
58 min
59 min
63 def _sample_border_color(image: Image.Image, rect: tuple[int, int, int, int]) -> tuple[int, int, int]:
66 range
66 max
66 min
67 max
67 min
68 samples.append
68 image.getpixel
69 range
69 max
69 min
70 max
70 min
71 samples.append
71 image.getpixel
74 list
74 zip
75 tuple
75 int
75 sorted
75 len
77 def _rect_area(rect: tuple[int, int, int, int]) -> int:
79 max
79 max
```

## tagan/auto_fix/text_repair.py

Text Repair Engine for TAGAN Phase 4.

```text
3 from __future__ import annotations
5 import re
6 from dataclasses import dataclass, field
7 from typing import Any
9 from tagan.auto_fix.schemas import PlannedFix
10 from tagan.core.validator import normalize_text
17 field
18 field
19 field
20 field
26 def repair(self, fixes: list[PlannedFix], *, prompt: str='') -> TextRepairResult:
27 TextRepairResult
29 dict
31 str(normalized.get('replacement_text', '')).strip
31 str
31 normalized.get
34 self._repair_from_evidence
37 result.replacements.append
40 result.removals.append
42 result.removals.append
45 str(normalized.get('target_text', '')).strip
45 str
45 normalized.get
48 result.insertions.append
50 result.layout_adjustments.append
53 def _repair_from_evidence(self, fix: dict[str, Any], prompt: str) -> str:
54 dict
54 fix.get
56 str(evidence.get(key) or '').strip
56 str
56 evidence.get
59 str(evidence.get('token') or '').strip
59 str
59 evidence.get
60 str(evidence.get('text') or '').strip
60 str
60 evidence.get
62 _replace_token
62 _spellcheck
63 ' '.join(prompt.split()).strip
63 ' '.join
63 prompt.split
64 normalize_text
69 def _spellcheck(token: str) -> str:
71 from spellchecker import SpellChecker
74 SpellChecker().correction
74 SpellChecker
75 str(correction or '').strip
75 str
78 def _replace_token(text: str, token: str, replacement: str) -> str:
81 re.sub
81 re.escape
```

## tagan/auto_fix/text_utils.py

Shared text utilities for deterministic auto-fix planning.

```text
3 from __future__ import annotations
5 import re
6 from difflib import SequenceMatcher
8 from tagan.core.validator import extract_expected_text, normalize_text
26 def infer_prompt_copy(prompt: str) -> list[str]:
29 extract_expected_text
31 _dedupe
33 re.findall
35 _dedupe
37 ' '.join(prompt.replace('\n', ' ').split()).strip
37 ' '.join
37 prompt.replace('\n', ' ').split
37 prompt.replace
38 cleaned.lower
39 any
39 len
44 def best_text_match(text: str, candidates: list[str]) -> tuple[str | None, float]:
47 normalize_text
50 normalize_text
58 SequenceMatcher(None, normalized, candidate_normalized).ratio
58 SequenceMatcher
64 def text_present(text: str, visible_text: list[str], *, threshold: float=0.82) -> bool:
67 best_text_match
67 len
67 ' '.join
71 def _dedupe(values: list[str]) -> list[str]:
72 set
75 normalize_text
78 seen.add
79 deduped.append
79 value.strip
```

## tagan/client.py

High-level TAGAN public API.

```text
3 from __future__ import annotations
5 import warnings
6 from typing import Any
8 from tagan.core.analyzer import analyze_creative
9 from tagan.runtime.backend_selector import BackendMode, BackendSelection, select_backend
10 from tagan.runtime.system_detector import SystemCapabilityReport, detect_system_capabilities
11 from tagan.schemas.report_schema import CreativeReport, RuntimeMetadata
17 def __init__(self, mode: BackendMode='auto', *, capabilities: SystemCapabilityReport | None=None) -> None:
24 detect_system_capabilities
25 select_backend
27 warnings.warn
29 def analyze(self, image: str, prompt: str, rules_path: str | None=None) -> CreativeReport:
37 analyze_creative
46 self.runtime_metadata
49 def fix(self, image: str, prompt: str, rules_path: str | None=None, output_path: str | None=None) -> dict[str, Any]:
58 from tagan.auto_fix.engine import fix_creative
60 fix_creative
69 self.runtime_metadata
72 def runtime_metadata(self) -> RuntimeMetadata:
83 def capability_report(self) -> dict[str, Any]:
86 self.capabilities.to_dict
```

## tagan/core/__init__.py

Core TAGAN analysis modules.

```text
```

## tagan/core/analyzer.py

Public Creative QA analyzer for TAGAN Phase 1.

```text
3 from __future__ import annotations
5 from tagan.policy import PolicyValidator
6 from tagan.policy.report_builder import ReportBuilder
7 from tagan.core.fallback import fallback_suggestion, should_route_to_vlm
8 from tagan.core.ocr import extract_text
9 from tagan.core.scoring import calculate_scores, determine_status
10 from tagan.core.validator import validate_creative_text
11 from tagan.core.visual_quality import analyze_visual_quality
12 from tagan.schemas.report_schema import CreativeReport, RuntimeMetadata, empty_report
13 from tagan.utils.image_loader import load_image
16 def analyze_creative(image_path: str, prompt: str, rules_path: str | None=None, *, enable_vlm_fallback: bool=True, vlm_adapter: str | None=None, real_vlm_enabled: bool | None=False, model_cache_dir: str | None=None, include_runtime: bool=False, runtime_metadata: RuntimeMetadata | None=None) -> CreativeReport:
35 load_image
36 empty_report
36 str
37 dict
37 _default_runtime_metadata
39 extract_text
39 str
41 from tagan.vlm.vlm_manager import VLMManager
43 VLMManager
52 vlm_manager.should_use_vlm
53 vlm_manager.analyze
53 str
59 vlm_manager.merge_ocr_with_vlm
61 validate_creative_text
70 analyze_visual_quality
70 str
71 validation.issues.extend
72 validation.suggestions.extend
74 should_route_to_vlm
80 fallback_suggestion
82 validation.suggestions.append
84 calculate_scores
95 determine_status
98 PolicyValidator.from_path(rules_path).validate
98 PolicyValidator.from_path
99 str
103 ReportBuilder.attach_policy_validation
107 str
107 runtime.get
108 str
108 runtime.get
109 bool
109 runtime.get
110 str
110 runtime.get
111 str
111 runtime.get
117 def _default_runtime_metadata(enable_vlm_fallback: bool, vlm_adapter: str | None) -> RuntimeMetadata:
```

## tagan/core/fallback.py

Fallback routing contract for future VLM analysis.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass
7 from tagan.core.visual_quality import VisualQualityResult
8 from tagan.schemas.report_schema import ExtractedText, Issue, Suggestion
11 dataclass
20 def should_route_to_vlm(*, extracted_text: list[ExtractedText], low_confidence: bool, issues: list[Issue], visual_quality: VisualQualityResult) -> FallbackDecision:
31 reasons.append
32 any
33 reasons.append
34 any
35 reasons.append
36 any
37 reasons.append
39 reasons.append
41 FallbackDecision
41 bool
44 def fallback_suggestion(decision: FallbackDecision) -> Suggestion | None:
```

## tagan/core/ocr.py

OCR extraction using EasyOCR with a VLM fallback placeholder.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass
6 from functools import lru_cache
7 from typing import Any
9 from tagan.schemas.report_schema import ExtractedText
16 dataclass
28 def _normalize_bbox(raw_bbox: Any) -> list[list[float]]:
31 isinstance
31 len
32 bbox.append
32 float
32 float
36 def _clean_ocr_text(text: str) -> str:
37 ' '.join(text.replace('\n', ' ').split()).strip
37 ' '.join
37 text.replace('\n', ' ').split
37 text.replace
40 def _is_noise_detection(text: str, confidence: float) -> bool:
41 _clean_ocr_text
42 cleaned.lower
43 ''.join
43 character.isalnum
48 len
53 lru_cache
54 _build_reader_cached(languages: tuple[str, ...])
55 import easyocr
57 easyocr.Reader
57 list
60 def _build_reader(languages: list[str]) -> Any:
61 _build_reader_cached
61 tuple
64 def extract_text(image_path: str, *, languages: list[str] | None=None, confidence_threshold: float=DEFAULT_CONFIDENCE_THRESHOLD) -> OCRResult:
78 _build_reader
79 reader.readtext
81 OCRResult
87 str
93 len
95 _clean_ocr_text
95 float
95 str
96 max
96 min
97 _is_noise_detection
99 confidences.append
100 entries.append
103 round
104 _normalize_bbox
108 sum
108 len
109 bool
112 OCRResult
115 round
```

## tagan/core/scoring.py

Scoring helpers for Creative QA reports.

```text
3 from __future__ import annotations
5 from tagan.core.visual_quality import VisualQualityResult
6 from tagan.core.validator import ValidationResult
7 from tagan.schemas.report_schema import ExtractedText, Issue, ReportStatus, Scores
10 def _clamp_score(value: float) -> int:
11 max
11 min
11 int
11 round
14 def _issue_penalty(issues: list[Issue], issue_type: str, penalty: int) -> int:
15 sum
18 def calculate_scores(*, extracted_text: list[ExtractedText], average_confidence: float, validation: ValidationResult, visual_quality: VisualQualityResult) -> Scores:
27 _issue_penalty
28 _issue_penalty
29 _issue_penalty
30 _issue_penalty
31 _issue_penalty
33 _clamp_score
41 _clamp_score
54 _clamp_score
56 _issue_penalty
61 _clamp_score
72 def determine_status(scores: Scores, issues: list[Issue]) -> ReportStatus:
75 any
```

## tagan/core/validator.py

Creative QA validation rules for Phase 1.

```text
3 from __future__ import annotations
5 import json
6 import re
7 from dataclasses import dataclass, field
8 from difflib import SequenceMatcher
9 from pathlib import Path
10 from typing import Any
12 from tagan.schemas.report_schema import ExtractedText, Issue, Suggestion
48 dataclass
52 field
53 field
54 field
55 field
56 field
59 dataclass
71 dataclass
76 field
79 def normalize_ocr_text(value: str) -> str:
82 value.lower().replace('�', "'").replace
82 value.lower().replace
82 value.lower
83 re.sub
84 re.sub
85 re.sub
86 re.sub
87 lowered.strip
90 def normalize_text(value: str) -> str:
93 re.sub
93 normalize_ocr_text
94 re.sub('\\s+', ' ', cleaned).strip
94 re.sub
97 def load_content_rules(rules_path: str | None) -> ContentRules:
105 ContentRules
107 Path(rules_path).expanduser().resolve
107 Path(rules_path).expanduser
107 Path
108 path.open
109 json.load
111 def list_of_strings(key: str) -> list[str]:
112 data.get
113 isinstance
115 isinstance
116 str
116 str(item).strip
116 str
119 ContentRules
120 list_of_strings
121 list_of_strings
122 list_of_strings
123 list_of_strings
124 list_of_strings
128 def extract_prompt_text_spec(prompt: str, content_rules: ContentRules | None=None) -> PromptTextSpec:
133 re.findall
134 str(match).strip
134 str
135 normalize_text
135 normalize_text
136 expected.append
139 expected.extend
142 normalize_text
142 normalize_text
146 re.findall
151 str(match).strip
151 str
152 normalize_text
152 normalize_text
153 optional.append
155 PromptTextSpec
158 def extract_expected_text(prompt: str, content_rules: ContentRules | None=None) -> list[str]:
161 extract_prompt_text_spec
164 def _contains_no_text_instruction(prompt: str) -> bool:
165 normalize_text
166 any
166 pattern.replace
169 def _similarity(left: str, right: str) -> float:
170 normalize_text
171 normalize_text
178 SequenceMatcher(None, left_normalized, right_normalized).ratio
178 SequenceMatcher
181 def _text_matches_any(text: str, candidates: list[str], threshold: float=0.82) -> bool:
182 any
182 _similarity
185 def _best_match(text: str, candidates: list[str]) -> tuple[str | None, float]:
188 _similarity
189 max
192 def _issue(issue_type: Issue['type'], severity: Issue['severity'], message: str, evidence: dict[str, Any]) -> Issue:
206 def _suggestion(issue_type: Suggestion['issue_type'], message: str) -> Suggestion:
210 def _spellcheck_tokens(text: str) -> list[str]:
211 re.findall
214 def _detect_spelling_issues(texts: list[str], content_rules: ContentRules) -> tuple[list[Issue], list[Suggestion]]:
219 from spellchecker import SpellChecker
223 SpellChecker
225 normalize_text
235 _spellcheck_tokens
238 spellchecker.unknown
239 normalize_text
239 token.isupper
241 sorted
241 set
242 spellchecker.correction
246 issues.append
247 _issue
255 suggestions.append
256 _suggestion
262 suggestions.append
263 _suggestion
272 def _prompt_known_terms(prompt: str) -> set[str]:
273 normalize_text
277 def validate_creative_text(*, prompt: str, extracted_text: list[ExtractedText], average_confidence: float, low_confidence: bool, vlm_fallback_recommended: bool, ocr_error: str | None=None, rules_path: str | None=None) -> ValidationResult:
289 load_content_rules
291 extract_prompt_text_spec
294 _contains_no_text_instruction
295 len
295 ' '.join
300 issues.append
301 _issue
308 suggestions.append
309 _suggestion
317 issues.append
318 _issue
323 round
328 suggestions.append
329 _suggestion
338 len
338 normalize_text
341 issues.append
342 _issue
349 suggestions.append
350 _suggestion
358 _best_match
361 normalize_text
361 normalize_text
362 issues.append
363 _issue
370 round
374 suggestions.append
375 _suggestion
381 issues.append
382 _issue
389 suggestions.append
390 _suggestion
399 _text_matches_any
402 issues.append
403 _issue
410 suggestions.append
411 _suggestion
417 _detect_spelling_issues
418 issues.extend
419 suggestions.extend
421 ' '.join
421 normalize_text
423 normalize_text
423 normalize_text
424 issues.append
425 _issue
432 suggestions.append
433 _suggestion
440 _text_matches_any
441 issues.append
442 _issue
449 suggestions.append
450 _suggestion
456 ' '.join
458 normalize_text
459 issues.append
460 _issue
467 suggestions.append
468 _suggestion
477 _text_matches_any
479 issues.append
480 _issue
487 suggestions.append
488 _suggestion
494 _prompt_known_terms
494 normalize_text
501 issues.append
502 _issue
506 sorted
506 sorted
509 suggestions.append
510 _suggestion
516 len
517 len
519 ValidationResult
```

## tagan/core/visual_quality.py

Visual quality analysis for TAGAN Phase 1.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass
6 from pathlib import Path
8 import cv2
9 import numpy as np
11 from tagan.schemas.report_schema import ExtractedText, Issue, Suggestion
14 dataclass
27 def _clamp_score(value: float) -> int:
28 max
28 min
28 int
28 round
31 def _issue(message: str, severity: str, evidence: dict) -> Issue:
40 def _suggestion(message: str) -> Suggestion:
44 def _local_contrast(gray: np.ndarray, entry: ExtractedText) -> float | None:
45 entry.get
48 int
48 len
49 int
49 len
53 max
53 min
54 max
54 min
55 min
55 max
56 min
56 max
59 float
59 np.std
62 def analyze_visual_quality(image_path: str, extracted_text: list[ExtractedText]) -> VisualQualityResult:
65 cv2.imread
67 VisualQualityResult
69 cv2.cvtColor
73 VisualQualityResult
83 float
83 cv2.Laplacian(gray, cv2.CV_64F).var
83 cv2.Laplacian
84 _clamp_score
86 float
86 np.std
89 _local_contrast
92 min
93 _clamp_score
94 min
95 max
97 gray.astype
97 cv2.GaussianBlur(gray, (3, 3), 0).astype
97 cv2.GaussianBlur
98 float
98 np.std
99 max
100 Path(image_path).stat
100 Path
101 max
102 max
103 _clamp_score
107 entry.get
110 len
112 height_ratios.append
112 max
112 min
114 min
115 _clamp_score
119 _clamp_score
130 issues.append
131 _issue
134 round
137 suggestions.append
137 _suggestion
140 issues.append
141 _issue
144 round
147 suggestions.append
147 _suggestion
150 issues.append
151 _issue
156 round
157 round
161 suggestions.append
161 _suggestion
164 issues.append
165 _issue
168 round
168 min
171 suggestions.append
171 _suggestion
175 issues.append
176 _issue
185 suggestions.append
185 _suggestion
187 VisualQualityResult
```

## tagan/policy/__init__.py

Optional content policy/rules validation for TAGAN.

```text
3 from tagan.policy.validator import PolicyValidator
```

## tagan/policy/base.py

Base validation primitives for TAGAN Phase 2.

```text
3 from __future__ import annotations
5 import logging
6 from abc import ABC, abstractmethod
7 from dataclasses import dataclass, field
8 from typing import Any
10 from tagan.schemas.report_schema import IssueSeverity, ReportStatus
13 logging.getLogger
16 dataclass
23 field
26 dataclass
38 field
39 field
43 def extend(self, other: 'ValidationResult') -> None:
44 self.issues.extend
45 self.suggestions.extend
46 min
47 _worst_status
50 def _worst_status(left: ReportStatus, right: ReportStatus) -> ReportStatus:
55 def score_from_issues(issues: list[ValidationIssue]) -> int:
59 sum
60 max
60 min
63 def status_from_score_and_issues(score: int, issues: list[ValidationIssue]) -> ReportStatus:
66 any
80 def __init__(self, rules: Any) -> None:
82 logging.getLogger
84 def run(self, context: dict[str, Any]) -> ValidationResult:
88 self.validate
90 self.logger.exception
91 ValidationIssue
95 str
97 ValidationResult
99 score_from_issues
100 status_from_score_and_issues
104 validate(self, context: dict[str, Any])
```

## tagan/policy/color_validator.py

Color palette validation for optional content rules.

```text
3 from __future__ import annotations
5 from collections import Counter
7 from PIL import Image
9 from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion
10 from tagan.policy.utils import color_distance
18 def validate(self, context: dict) -> ValidationResult:
20 ValidationResult
22 context.get
23 _analyze_palette
30 ValidationResult
33 ValidationResult
35 ValidationIssue
40 _rgb_to_hex
41 sorted
44 round
48 ValidationSuggestion
52 ValidationResult
55 def _analyze_palette(*, image_path: str, allowed_colors: tuple[tuple[int, int, int], ...], tolerance: float, neutral_colors_allowed: bool) -> dict | None:
63 Image.open
64 image.convert('RGB').resize
64 image.convert
68 hasattr
69 list
69 image.get_flattened_data
71 list
71 image.getdata
75 _is_neutral
79 min
79 color_distance
82 _dominant_colors
91 def _dominant_colors(image_path: str, max_colors: int=8) -> list[tuple[int, int, int]]:
93 Image.open
94 image.convert('RGB').resize
94 image.convert
95 image.quantize(colors=16, method=Image.Quantize.MEDIANCUT).convert
95 image.quantize
99 hasattr
100 list
100 quantized.get_flattened_data
102 list
102 quantized.getdata
103 Counter
106 counter.most_common
107 _is_neutral
109 counter.most_common
112 def _is_neutral(color: tuple[int, int, int]) -> bool:
114 max
114 min
118 def _rgb_to_hex(color: tuple[int, int, int]) -> str:
```

## tagan/policy/disclaimer_validator.py

Required disclaimer validation.

```text
3 from __future__ import annotations
5 from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion
6 from tagan.policy.rules import DisclaimerRule
7 from tagan.policy.utils import best_similarity, contains_phrase, normalize_term
15 def validate(self, context: dict) -> ValidationResult:
16 context.get
21 _find_disclaimer_match
25 best_similarity
29 round
30 issues.append
31 ValidationIssue
38 suggestions.append
39 ValidationSuggestion
46 _region_for_match
47 set
48 issues.append
49 ValidationIssue
57 list
61 suggestions.append
62 ValidationSuggestion
68 _height_ratio
69 float
69 match.get
71 issues.append
72 ValidationIssue
79 round
81 round
86 suggestions.append
87 ValidationSuggestion
93 ValidationResult
96 def _find_disclaimer_match(rule: DisclaimerRule, extracted_text: list[dict]) -> dict | None:
98 str
98 entry.get
99 contains_phrase
99 normalize_term
99 normalize_term
104 def _height_ratio(entry: dict) -> float:
105 entry.get
108 len
109 entry.get
109 entry.get
110 max
110 min
113 def _center(entry: dict) -> tuple[float, float]:
114 entry.get
117 len
118 len
119 entry.get
119 entry.get
120 entry.get
120 entry.get
121 min
121 max
121 min
121 max
124 def _region_for_match(entry: dict) -> str:
125 _center
```

## tagan/policy/offer_validator.py

Offer, price, and date validation.

```text
3 from __future__ import annotations
5 import re
6 from datetime import date, datetime
8 from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion
11 re.compile
12 re.compile
13 re.compile
14 re.compile
22 def validate(self, context: dict) -> ValidationResult:
23 context.get
33 price_pattern.search
34 issues.append
35 ValidationIssue
42 suggestions.append
43 ValidationSuggestion
49 PERCENT_PATTERN.search
50 issues.append
51 ValidationIssue
58 suggestions.append
59 ValidationSuggestion
65 DATE_PATTERN.findall
67 issues.append
68 ValidationIssue
75 suggestions.append
76 ValidationSuggestion
84 datetime.strptime(value, '%m/%d/%Y').date
84 datetime.strptime
85 date.today
86 issues.append
87 ValidationIssue
94 suggestions.append
95 ValidationSuggestion
101 ValidationResult
```

## tagan/policy/report_builder.py

Report construction helpers for Phase 2.

```text
3 from __future__ import annotations
5 from copy import deepcopy
6 from typing import Any
8 from tagan.policy.base import ValidationIssue, ValidationResult, ValidationSuggestion
9 from tagan.policy.rules import ContentRules
16 build_policy_validation(rules: ContentRules, result: ValidationResult)
20 _issue_to_dict
21 _suggestion_to_dict
26 attach_policy_validation(report: dict[str, Any], policy_validation: dict[str, Any])
27 deepcopy
32 def _issue_to_dict(issue: ValidationIssue) -> dict[str, Any]:
41 def _suggestion_to_dict(suggestion: ValidationSuggestion) -> dict[str, Any]:
```

## tagan/policy/rules.py

Content rule loading and normalization.

```text
3 from __future__ import annotations
5 import json
6 from dataclasses import dataclass, field
7 from pathlib import Path
8 from typing import Any
10 from tagan.policy.utils import normalize_term, parse_color
13 dataclass
17 field
18 field
21 dataclass
29 dataclass
40 dataclass
45 field
46 field
47 field
48 field
50 field
56 field
57 field
58 field
61 normalized_required_terms(self)
62 normalize_term
64 terms.add
64 normalize_term
68 def _strings(value: Any) -> list[str]:
71 isinstance
72 value.strip
73 isinstance
74 str
74 str(item).strip
74 str
78 def _set(value: Any) -> set[str]:
79 _strings
82 def _forbidden_terms(value: Any) -> tuple[set[str], set[str]]:
83 set
84 set
87 isinstance
89 isinstance
90 str(item.get('text') or '').strip
90 str
90 item.get
93 terms.add
94 bool
94 item.get
95 fuzzy_terms.add
96 str(item).strip
96 str
97 terms.add
97 str
101 def _disclaimer_rules(value: Any) -> tuple[set[str], tuple[DisclaimerRule, ...]]:
102 set
105 tuple
106 isinstance
108 isinstance
109 str(item.get('text') or '').strip
109 str
109 item.get
112 texts.add
113 tuple
113 _strings
113 item.get
114 rules.append
115 DisclaimerRule
117 bool
117 item.get
119 float
119 item.get
120 float
120 item.get
123 str(item).strip
123 str
124 str
125 texts.add
126 rules.append
126 DisclaimerRule
127 tuple
130 def load_content_rules(path: str) -> ContentRules:
133 Path(path).expanduser().resolve
133 Path(path).expanduser
133 Path
134 rules_path.open
135 json.load
137 data.get
138 data.get
139 _set
139 data.get
140 tuple
141 parse_color
143 _forbidden_terms
144 data.get
144 data.get
146 _disclaimer_rules
147 data.get
147 data.get
149 str(data.get('color_mode') or 'tolerant').lower
149 str
149 data.get
152 ContentRules
153 str
153 data.get
154 _set
154 data.get
154 data.get
162 float
162 data.get
163 float
163 data.get
164 bool
164 data.get
165 OfferRules
166 normalize_term
166 _strings
166 offer_data.get
167 _strings
167 offer_data.get
169 DateRules
170 date_data.get
170 str
170 date_data.get
171 bool
171 date_data.get
173 _strings
173 data.get
```

## tagan/policy/text_validator.py

Text validation for optional content rules.

```text
3 from __future__ import annotations
5 from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion
6 from tagan.policy.utils import best_similarity, compact_tokens, contains_phrase, normalize_compact, normalize_term, tokenize
14 def validate(self, context: dict) -> ValidationResult:
15 context.get
16 context.get
17 tokenize
18 normalize_compact
21 set
24 any
24 contains_phrase
25 list
26 best_similarity
28 issues.append
29 ValidationIssue
37 round
41 suppressed_secondary.add
41 normalize_compact
42 suggestions.append
43 ValidationSuggestion
52 round
53 suppressed_secondary.add
53 normalize_compact
54 issues.append
55 ValidationIssue
62 suggestions.append
63 ValidationSuggestion
69 normalize_compact
70 compact_tokens
72 normalize_compact
75 next
76 visible_compact.items
81 best_similarity
84 issues.append
85 ValidationIssue
92 suggestions.append
93 ValidationSuggestion
98 suppressed_secondary.add
98 normalize_compact
102 set
103 allowed_text.update
103 normalize_term
104 allowed_text.update
104 normalize_term
106 normalize_term
107 normalize_compact
112 any
112 contains_phrase
112 contains_phrase
114 best_similarity
117 any
117 char.isdigit
119 issues.append
120 ValidationIssue
127 suggestions.append
128 ValidationSuggestion
134 ValidationResult
```

## tagan/policy/utils.py

Utility functions for content-rules validation.

```text
3 from __future__ import annotations
5 import re
6 from difflib import SequenceMatcher
7 from typing import Iterable
22 def normalize_term(value: str) -> str:
23 re.sub
23 value.lower
24 re.sub
25 re.sub
26 re.sub
27 re.sub('\\s+', ' ', cleaned).strip
27 re.sub
30 def normalize_compact(value: str) -> str:
33 re.sub
33 normalize_term
36 def tokenize(value: str) -> set[str]:
37 re.split
37 normalize_term
40 def compact_tokens(value: str) -> set[str]:
41 tokenize
42 normalize_compact
43 compacted.add
43 normalize_compact
47 def contains_phrase(haystack: str, phrase: str) -> bool:
48 normalize_term
49 normalize_term
53 def best_similarity(term: str, candidates: Iterable[str]) -> tuple[str | None, float]:
56 normalize_term
58 normalize_term
61 SequenceMatcher(None, normalized, candidate_normalized).ratio
61 SequenceMatcher
68 def parse_color(value: str) -> tuple[int, int, int] | None:
69 COLOR_NAMES.get
69 value.lower
70 re.fullmatch
73 int
74 int
75 int
79 def color_distance(left: tuple[int, int, int], right: tuple[int, int, int]) -> float:
80 sum
80 range
```

## tagan/policy/validator.py

Content policy/rules validation orchestrator.

```text
3 from __future__ import annotations
5 from pathlib import Path
6 from typing import Any
8 from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion, score_from_issues, status_from_score_and_issues
16 from tagan.policy.color_validator import ColorValidator
17 from tagan.policy.disclaimer_validator import DisclaimerValidator
18 from tagan.policy.offer_validator import OfferValidator
19 from tagan.policy.report_builder import ReportBuilder
20 from tagan.policy.rules import ContentRules, load_content_rules
21 from tagan.policy.text_validator import TextValidator
22 from tagan.policy.utils import normalize_term
23 from tagan.policy.utils import normalize_compact
24 from tagan.schemas.report_schema import ExtractedText
30 def __init__(self, rules: ContentRules) -> None:
32 sorted
34 TextValidator
35 DisclaimerValidator
36 OfferValidator
37 ColorValidator
43 from_path(cls, rules_path: str)
44 cls
44 load_content_rules
46 def validate(self, *, image_path: str, prompt: str, extracted_text: list[ExtractedText]) -> dict[str, Any]:
54 ' '.join
56 str
56 Path(image_path).expanduser().resolve
56 Path(image_path).expanduser
56 Path
61 normalize_term
67 validator.run
68 issues.extend
69 suggestions.extend
70 any
73 _dedupe_issues
74 _dedupe_suggestions
75 score_from_issues
76 status_from_score_and_issues
78 ValidationResult
84 ReportBuilder.build_policy_validation
86 def _dedupe_issues(issues: list[ValidationIssue]) -> list[ValidationIssue]:
87 _suppress_lower_priority_secondary_issues
88 set
90 sorted
90 _issue_priority
94 seen.add
95 deduped.append
99 def _issue_priority(issue_type: str) -> int:
113 priorities.get
116 def _suppress_lower_priority_secondary_issues(issues: list[ValidationIssue]) -> list[ValidationIssue]:
126 normalize_compact
126 str
126 issue.evidence.get
128 issue.evidence.get
135 normalize_compact
135 str
135 issue.evidence.get
138 filtered.append
142 def _dedupe_suggestions(suggestions: list[ValidationSuggestion]) -> list[ValidationSuggestion]:
143 set
149 seen.add
150 deduped.append
```

## tagan/runtime/__init__.py

Runtime capability detection and backend selection for TAGAN.

```text
3 from tagan.runtime.backend_selector import BackendSelection, select_backend
4 from tagan.runtime.system_detector import SystemCapabilityReport, detect_system_capabilities
```

## tagan/runtime/backend_selector.py

Backend selection policy for CPU-first TAGAN execution.

```text
3 from __future__ import annotations
5 from dataclasses import asdict, dataclass
6 from typing import Any, Literal
8 from tagan.runtime.system_detector import SystemCapabilityReport, detect_system_capabilities
15 dataclass
26 def to_dict(self) -> dict[str, Any]:
29 asdict
32 def select_backend(requested_mode: BackendMode='auto', capabilities: SystemCapabilityReport | None=None) -> BackendSelection:
39 raise ValueError('TAGAN mode must be one of: core, lightweight, advanced, auto')
39 ValueError
41 detect_system_capabilities
43 BackendSelection
50 _hardware_target
51 _select_available
55 def _hardware_target(capabilities: SystemCapabilityReport) -> SelectedMode:
65 def _select_available(requested_mode: BackendMode, target: SelectedMode, capabilities: SystemCapabilityReport) -> BackendSelection:
73 _core_reason
74 BackendSelection
84 BackendSelection
89 _core_reason
90 _core_warning
96 _unavailable_reason
97 BackendSelection
105 _vlm_available
109 BackendSelection
113 _adapter_for_mode
118 _unavailable_reason
119 BackendSelection
129 def _vlm_available(mode: SelectedMode, capabilities: SystemCapabilityReport) -> bool:
133 packages.get
133 packages.get
136 bool
136 capabilities.cached_models.get
137 bool
138 packages.get
139 packages.get
140 capabilities.cached_models.get
146 def _adapter_for_mode(mode: SelectedMode) -> str:
154 def _core_reason(capabilities: SystemCapabilityReport) -> str:
164 def _core_warning(requested_mode: BackendMode, capabilities: SystemCapabilityReport) -> str:
167 _core_reason
170 def _unavailable_reason(target: SelectedMode, capabilities: SystemCapabilityReport) -> str:
171 sorted
172 capabilities.optional_packages.items
174 {'lightweight': 'florence', 'advanced': 'qwen'}.get
180 parts.append
180 ', '.join
181 capabilities.cached_models.get
182 parts.append
183 parts.append
184 ' '.join
```

## tagan/runtime/system_detector.py

System capability detection for CPU-first backend selection.

```text
3 from __future__ import annotations
5 import importlib.util
6 import os
7 import platform
8 import sys
9 from dataclasses import asdict, dataclass
10 from pathlib import Path
11 from typing import Any
28 dataclass
43 def to_dict(self) -> dict[str, Any]:
46 asdict
49 def detect_system_capabilities() -> SystemCapabilityReport:
57 _detect_optional_packages
62 optional_packages.get
64 import torch
66 bool
66 torch.cuda.is_available
67 torch.cuda.device_count
68 str
68 torch.cuda.get_device_name
69 round
69 float
69 torch.cuda.get_device_properties
75 _model_cache_dir
76 _detect_cached_models
77 SystemCapabilityReport
78 platform.system
79 platform.platform
80 sys.version.split
81 _total_ram_gb
87 str
91 def _detect_optional_packages() -> dict[str, bool]:
92 importlib.util.find_spec
95 def _total_ram_gb() -> float:
97 import psutil
99 round
99 float
99 psutil.virtual_memory
103 hasattr
105 int
105 os.sysconf
106 int
106 os.sysconf
107 round
107 float
111 platform.system
112 _windows_total_ram_gb
116 def _windows_total_ram_gb() -> float:
118 import ctypes
133 MemoryStatusEx
134 ctypes.sizeof
135 ctypes.windll.kernel32.GlobalMemoryStatusEx
135 ctypes.byref
136 round
136 float
141 def _model_cache_dir() -> Path | None:
142 os.environ.get
144 Path(configured).expanduser
144 Path
146 os.environ.get
148 Path(value).expanduser
148 Path
150 Path.home
153 def _detect_cached_models(cache_dir: Path | None) -> dict[str, bool]:
154 cache_dir.exists
158 MODEL_CACHE_NAMES.items
159 _model_exists
163 def _model_exists(cache_dir: Path, cache_name: str) -> bool:
165 any
165 (cache_dir / marker).exists
172 any
172 candidate.exists
```

## tagan/schemas/__init__.py

Report schema definitions for TAGAN.

```text
```

## tagan/schemas/report_schema.py

Typed report structures used by TAGAN Phase 1.

```text
3 from __future__ import annotations
5 from typing import Any, Literal, NotRequired, TypedDict
79 def empty_report(image_path: str, prompt: str) -> CreativeReport:
```

## tagan/utils/__init__.py

Utility helpers for TAGAN.

```text
```

## tagan/utils/image_loader.py

Image loading and validation helpers.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass
6 from pathlib import Path
9 dataclass
24 def _pil_channel_count(mode: str) -> int:
36 def load_image(image_path: str) -> LoadedImage:
44 Path(image_path).expanduser().resolve
44 Path(image_path).expanduser
44 Path
45 path.exists
46 raise ImageLoadError(f'Image does not exist: {path}')
46 ImageLoadError
47 path.is_file
48 raise ImageLoadError(f'Image path is not a file: {path}')
48 ImageLoadError
51 from PIL import Image, UnidentifiedImageError
53 raise ImageLoadError('Image loading requires Pillow. Install dependencies with `pip install -r requirements.txt`.') from exc
53 ImageLoadError
59 Image.open
60 image.load
64 raise ImageLoadError(f'Could not load image with Pillow: {path}') from exc
64 ImageLoadError
68 import cv2
70 _pil_channel_count
72 cv2.imread
72 str
74 raise ImageLoadError(f'Could not decode image with OpenCV: {path}')
74 ImageLoadError
75 tuple
77 LoadedImage
```

## tagan/vlm/__init__.py

Vision-language intelligence layer for TAGAN Phase 3.

```text
3 from tagan.vlm.vlm_manager import FlorenceAdapter, QwenVLAdapter, VLMManager
```

## tagan/vlm/base_vlm.py

Abstract VLM adapter interface.

```text
3 from __future__ import annotations
5 import os
6 from abc import ABC, abstractmethod
8 from tagan.vlm.schemas import ImageUnderstanding
16 def __init__(self, model_name: str | None=None, *, real_vlm_enabled: bool | None=None, model_cache_dir: str | None=None, local_files_only: bool=True) -> None:
27 os.environ.get
31 os.environ.get
36 load_model(self)
40 analyze_image(self, image_path: str, prompt: str='')
```

## tagan/vlm/image_understanding.py

Image-understanding orchestration.

```text
3 from __future__ import annotations
5 from tagan.vlm.schemas import ImageUnderstanding
6 from tagan.vlm.vlm_manager import VLMManager
12 def __init__(self, manager: VLMManager | None=None) -> None:
13 VLMManager
15 def extract(self, image_path: str, prompt: str='', adapter_name: str | None=None) -> ImageUnderstanding:
16 self.manager.get_adapter(adapter_name).analyze_image
16 self.manager.get_adapter
```

## tagan/vlm/layout_validator.py

Layout validation for Phase 3.

```text
3 from __future__ import annotations
5 from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion
11 def validate(self, understanding: ImageUnderstanding) -> ValidationScore:
19 issues.append
29 issues.append
39 issues.append
48 suggestions.append
54 ValidationScore
54 max
```

## tagan/vlm/object_validator.py

Object validation using structured VLM output.

```text
3 from __future__ import annotations
5 import re
7 from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion
16 def validate(self, prompt: str, understanding: ImageUnderstanding) -> ValidationScore:
17 prompt.lower
19 ValidationScore
20 item.lower
21 sorted
21 any
22 max
22 int
22 round
22 len
22 len
26 issues.append
31 sorted
34 suggestions.append
37 ValidationScore
```

## tagan/vlm/prompt_alignment.py

Prompt/image alignment validation for Phase 3.

```text
3 from __future__ import annotations
5 import re
7 from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion
13 def validate(self, prompt: str, understanding: ImageUnderstanding) -> ValidationScore:
14 _key_terms
15 _represented_terms
17 ValidationScore
18 sorted
19 max
19 int
19 round
19 len
19 len
23 issues.append
31 suggestions.append
37 ValidationScore
40 def _key_terms(prompt: str) -> set[str]:
42 re.findall
42 prompt.lower
45 def _represented_terms(understanding: ImageUnderstanding) -> set[str]:
46 ' '.join([understanding['caption'], understanding['scene']] + understanding['objects'] + [region['content'] for region in understanding['text_regions']]).lower
46 ' '.join
51 set
51 re.findall
```

## tagan/vlm/scene_validator.py

Scene-context validation for Phase 3.

```text
3 from __future__ import annotations
5 from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion
11 def validate(self, prompt: str, understanding: ImageUnderstanding) -> ValidationScore:
12 prompt.lower
13 understanding['scene'].lower
24 any
26 issues.append
34 suggestions.append
40 ValidationScore
40 max
```

## tagan/vlm/schemas.py

Typed structures for TAGAN Phase 3 VLM analysis.

```text
3 from __future__ import annotations
5 from dataclasses import dataclass, field
6 from typing import Any, Literal, TypedDict
71 dataclass
76 field
77 field
80 def empty_layout() -> LayoutSummary:
90 def empty_understanding() -> ImageUnderstanding:
96 empty_layout
```

## tagan/vlm/unified_report.py

Unified Phase 1 + Phase 2 + Phase 3 report construction.

```text
3 from __future__ import annotations
5 from copy import deepcopy
6 from typing import Any
8 from tagan.vlm.schemas import VLMAnalysis
11 def build_unified_report(*, phase_1_report: dict[str, Any], vlm_analysis: VLMAnalysis | None, runtime_metadata: dict[str, Any] | None=None) -> dict[str, Any]:
19 deepcopy
20 phase_1.pop
21 phase_1.pop
45 _summary
57 def _summary(phase_1: dict[str, Any], phase_2: dict[str, Any] | None, vlm_analysis: VLMAnalysis, runtime: dict[str, Any] | None) -> str:
63 phase_1.get
65 parts.append
65 phase_2.get
67 parts.append
67 runtime.get
68 parts.append
70 vlm_analysis.get
73 '; '.join
```

## tagan/vlm/vlm_manager.py

VLM adapter registry, fallback routing, and OCR/VLM merging.

```text
3 from __future__ import annotations
5 import json
6 import re
7 from collections.abc import Callable
8 from difflib import SequenceMatcher
9 from pathlib import Path
10 from typing import Any
12 from PIL import Image
14 from tagan.core.ocr import OCRResult
15 from tagan.schemas.report_schema import ExtractedText
16 from tagan.vlm.base_vlm import BaseVLM
17 from tagan.vlm.schemas import ImageUnderstanding, VLMAnalysis, empty_understanding
33 def load_model(self) -> None:
40 import torch
41 from transformers import AutoModelForCausalLM, AutoProcessor
46 torch.cuda.is_available
48 _model_load_kwargs
50 AutoModelForCausalLM.from_pretrained
56 AutoProcessor.from_pretrained
69 FlorenceAdapter._model_cache.to
70 FlorenceAdapter._model_cache.eval
73 def analyze_image(self, image_path: str, prompt: str='') -> ImageUnderstanding:
74 self.load_model
77 _run_florence_caption
83 _understanding_from_model_text
86 _heuristic_understanding
87 _heuristic_understanding
97 def load_model(self) -> None:
104 import torch
105 from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
113 _model_load_kwargs
115 torch.cuda.is_available
120 Qwen2_5_VLForConditionalGeneration.from_pretrained
132 torch.cuda.is_available
133 QwenVLAdapter._model_cache.to
134 QwenVLAdapter._model_cache.eval
136 AutoProcessor.from_pretrained
138 _model_load_kwargs
148 def analyze_image(self, image_path: str, prompt: str='') -> ImageUnderstanding:
149 self.load_model
152 _run_qwen_analysis
158 _understanding_from_model_text
161 _heuristic_understanding
162 _heuristic_understanding
168 def __init__(self, *, default_adapter: str='florence', ocr_confidence_threshold: float=0.55, real_vlm_enabled: bool | None=None, model_cache_dir: str | None=None, local_files_only: bool=True) -> None:
189 def register_adapter(self, name: str, adapter_cls: type[BaseVLM]) -> None:
194 def get_adapter(self, name: str | None=None) -> BaseVLM:
199 raise ValueError(f'Unknown VLM adapter: {adapter_name}')
199 ValueError
208 def should_use_vlm(self, ocr_result: OCRResult) -> bool:
217 def analyze(self, image_path: str, prompt: str, *, adapter_name: str | None=None, fallback_used: bool=True) -> VLMAnalysis:
227 self.get_adapter
228 adapter.analyze_image
229 getattr
230 from tagan.vlm.object_validator import ObjectValidator
231 from tagan.vlm.prompt_alignment import PromptAlignmentValidator
232 from tagan.vlm.layout_validator import LayoutValidator
233 from tagan.vlm.scene_validator import SceneValidator
235 PromptAlignmentValidator().validate
235 PromptAlignmentValidator
236 ObjectValidator().validate
236 ObjectValidator
237 LayoutValidator().validate
237 LayoutValidator
238 SceneValidator().validate
238 SceneValidator
240 _dedupe_issues
243 _dedupe_suggestions
266 def merge_ocr_with_vlm(self, ocr_result: OCRResult, vlm_analysis: VLMAnalysis) -> OCRResult:
269 _normalize_text
270 list
271 vlm_analysis.get
272 region.get('content', '').strip
272 region.get
273 _normalize_text
276 existing.add
277 merged.append
277 region.get
279 sum
279 len
280 OCRResult
283 round
290 def _model_load_kwargs(model_cache_dir: str | None, local_files_only: bool) -> dict[str, Any]:
297 def _heuristic_understanding(image_path: str, prompt: str, *, caption: str='') -> ImageUnderstanding:
298 empty_understanding
299 Path
301 Image.open
306 prompt.lower
312 any
313 objects.append
315 _caption_from_prompt
317 _scene_from_prompt
319 any
328 def _run_florence_caption(model: Any, processor: Any, image_path: str, device: str) -> str:
330 Image.open
331 raw_image.convert
332 processor(text=task_prompt, images=image, return_tensors='pt').to
332 processor
333 model.generate
340 processor.batch_decode
341 processor.post_process_generation
346 isinstance
346 parsed.get
347 str(caption).strip
347 str
350 def _run_qwen_analysis(model: Any, processor: Any, image_path: str, prompt: str) -> str:
351 from qwen_vl_utils import process_vision_info
365 str
365 Path(image_path).resolve
365 Path
370 processor.apply_chat_template
371 process_vision_info
372 processor
379 next
379 model.parameters
380 inputs.to
381 model.generate
383 zip
383 len
385 processor.batch_decode(generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0].strip
385 processor.batch_decode
392 def _understanding_from_model_text(image_path: str, prompt: str, model_text: str) -> ImageUnderstanding:
393 _heuristic_understanding
394 _extract_json_object
398 isinstance
398 parsed['caption'].strip
398 parsed.get
399 parsed['caption'].strip
400 isinstance
400 parsed.get
401 str(item).strip
401 str(item).strip
401 str
401 str
402 isinstance
402 parsed['scene'].strip
402 parsed.get
403 parsed['scene'].strip
404 isinstance
404 parsed.get
405 _coerce_text_regions
406 isinstance
406 parsed.get
407 understanding['layout'].update
407 _coerce_layout
411 def _extract_json_object(text: str) -> dict[str, Any] | None:
412 text.strip
414 re.search
416 candidates.append
416 match.group
419 json.loads
422 isinstance
427 def _coerce_text_regions(value: list[Any]) -> list[dict[str, Any]]:
430 isinstance
432 str(item.get('content', '')).strip
432 str
432 item.get
436 float
436 item.get
439 regions.append
442 str(item.get('position', 'unknown')).strip
442 str
442 item.get
443 max
443 min
449 def _coerce_layout(value: dict[str, Any]) -> dict[str, Any]:
453 str(value[key]).strip
453 str
458 max
458 min
458 float
464 def _caption_from_prompt(prompt: str, width: int, height: int) -> str:
471 def _scene_from_prompt(prompt: str) -> str:
472 prompt.lower
482 def _normalize_text(value: str) -> str:
483 ''.join
483 character.lower
483 character.isalnum
486 def _dedupe_issues(issues: list[dict]) -> list[dict]:
487 set
490 issue.get
490 issue.get
493 seen.add
494 deduped.append
498 def _dedupe_suggestions(suggestions: list[dict]) -> list[dict]:
499 set
502 suggestion.get
502 suggestion.get
505 seen.add
506 deduped.append
```

## tests/test_phase1_analyzer.py

End-to-end Phase 1 tests using generated images and deterministic OCR.

```text
3 from __future__ import annotations
5 import json
6 from pathlib import Path
8 import pytest
9 from PIL import Image, ImageDraw
11 import tagan.core.analyzer as analyzer_module
12 from tagan import analyze_creative
13 from tagan.core.ocr import OCRResult
14 from tagan.utils.image_loader import ImageLoadError
41 def _make_image(path: Path, text: str | None, *, low_contrast: bool=False) -> Path:
44 Image.new
46 ImageDraw.Draw
47 draw.text
48 image.save
52 pytest.fixture
53 sample_images(tmp_path: Path)
55 _make_image
56 _make_image
57 _make_image
58 _make_image
59 _make_image
63 def _ocr_entry(text: str, confidence: float) -> dict:
71 def _stub_ocr(monkeypatch: pytest.MonkeyPatch, mapping: dict[str, OCRResult]) -> None:
72 def fake_extract_text(image_path: str) -> OCRResult:
73 Path
75 monkeypatch.setattr
78 def _assert_report_shape(report: dict) -> None:
79 assert set(report) == REQUIRED_REPORT_KEYS
79 set
80 assert isinstance(report['image_path'], str)
80 isinstance
81 assert isinstance(report['prompt'], str)
81 isinstance
82 assert isinstance(report['extracted_text'], list)
82 isinstance
83 assert isinstance(report['issues'], list)
83 isinstance
84 assert isinstance(report['suggestions'], list)
84 isinstance
85 assert set(report['scores']) == REQUIRED_SCORE_KEYS
85 set
86 assert report['status'] in {'pass', 'review_required', 'fail'}
87 json.dumps
90 def _issue_types(report: dict) -> set[str]:
94 def test_required_project_structure_exists() -> None:
95 Path(file_path).exists
95 Path
96 assert missing == []
99 def test_analyzer_runs_clean_correct_text(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
100 _stub_ocr
103 OCRResult
104 _ocr_entry
113 analyze_creative
113 str
115 _assert_report_shape
116 assert report['extracted_text'][0]['text'] == 'Fresh Start'
117 assert report['issues'] == []
118 assert report['suggestions'] == []
119 assert report['status'] == 'pass'
120 assert report['scores']['overall'] >= 90
123 def test_analyzer_detects_spelling_mistake(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
124 _stub_ocr
127 OCRResult
128 _ocr_entry
137 analyze_creative
137 str
139 _assert_report_shape
140 assert 'spelling_mistake' in _issue_types(report)
140 _issue_types
141 assert report['status'] == 'review_required'
144 def test_analyzer_accepts_no_text_when_prompt_requests_no_text(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
148 _stub_ocr
151 OCRResult
161 analyze_creative
161 str
163 _assert_report_shape
164 assert report['extracted_text'] == []
165 assert report['issues'] == []
166 assert report['status'] == 'pass'
169 def test_analyzer_detects_low_contrast_unreadable_text(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
173 _stub_ocr
176 OCRResult
177 _ocr_entry
186 analyze_creative
186 str
188 _assert_report_shape
189 assert 'unreadable_text' in _issue_types(report)
189 _issue_types
190 assert report['status'] in {'review_required', 'fail'}
191 assert report['scores']['readability'] < 50
194 def test_analyzer_detects_prompt_mismatch(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
195 _stub_ocr
198 OCRResult
199 _ocr_entry
208 analyze_creative
208 str
210 _assert_report_shape
211 assert {'missing_expected_text', 'irrelevant_text'}.issubset(_issue_types(report))
211 {'missing_expected_text', 'irrelevant_text'}.issubset
211 _issue_types
212 assert report['status'] == 'fail'
215 def test_invalid_image_path_raises_image_load_error() -> None:
216 pytest.raises
217 analyze_creative
220 def test_empty_prompt_does_not_crash(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
221 _stub_ocr
224 OCRResult
225 _ocr_entry
234 analyze_creative
234 str
236 _assert_report_shape
237 assert report['prompt'] == ''
238 assert report['status'] in {'pass', 'review_required'}
241 def test_unsupported_file_type_raises_image_load_error(tmp_path: Path) -> None:
243 bad_file.write_text
245 pytest.raises
246 analyze_creative
246 str
249 def test_ocr_returns_empty_text_for_expected_prompt(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
253 _stub_ocr
256 OCRResult
266 analyze_creative
266 str
268 _assert_report_shape
269 assert {'unreadable_text', 'missing_expected_text'}.issubset(_issue_types(report))
269 {'unreadable_text', 'missing_expected_text'}.issubset
269 _issue_types
270 assert report['status'] == 'fail'
```

## tests/test_phase2_policy_validation.py

Phase 2 content-rules validation tests.

```text
3 from __future__ import annotations
5 import json
6 from pathlib import Path
8 import pytest
9 from PIL import Image
11 import tagan.core.analyzer as analyzer_module
12 from tagan import analyze_creative
13 from tagan.policy.color_validator import ColorValidator
14 from tagan.policy.disclaimer_validator import DisclaimerValidator
15 from tagan.policy.offer_validator import OfferValidator
16 from tagan.policy.rules import ContentRules, load_content_rules
17 from tagan.policy.text_validator import TextValidator
18 from tagan.policy.validator import PolicyValidator
19 from tagan.core.ocr import OCRResult
22 def _content_rules_data() -> dict:
38 pytest.fixture
39 rules_file(tmp_path: Path)
41 path.write_text
41 json.dumps
41 _content_rules_data
45 pytest.fixture
46 allowed_color_image(tmp_path: Path)
48 Image.new('RGB', (480, 280), '#1e6678').save
48 Image.new
52 pytest.fixture
53 wrong_color_image(tmp_path: Path)
55 Image.new('RGB', (480, 280), '#cc3333').save
55 Image.new
59 def _entry(text: str, confidence: float=0.96, *, top: float=10.0, bottom: float=42.0, image_width: float=480.0, image_height: float=280.0) -> dict:
77 def _two_color_image(path: Path, left: str, right: str) -> Path:
78 Image.new
79 Image.new('RGB', (1, 1), right).getpixel
79 Image.new
80 range
81 range
82 image.putpixel
83 image.save
87 def _hardening_rules_data(*, color_mode: str='strict', color_tolerance: int | None=None) -> dict:
116 def _hardening_rules(tmp_path: Path, *, color_mode: str='strict', color_tolerance: int | None=None) -> Path:
118 path.write_text
119 json.dumps
119 _hardening_rules_data
125 def _hardening_entries(disclaimer: dict | None=None, extra: list[dict] | None=None) -> list[dict]:
127 _entry
128 _entry
129 _entry
130 _entry
132 entries.append
132 _entry
133 entries.extend
137 def _valid_entries() -> list[dict]:
139 _entry
140 _entry
141 _entry
142 _entry
143 _entry
147 def _context(image_path: Path, entries: list[dict]) -> dict:
149 ' '.join
151 str
156 combined.lower
160 def _stub_ocr(monkeypatch: pytest.MonkeyPatch, entries: list[dict], image_name: str) -> None:
161 def fake_extract_text(image_path: str) -> OCRResult:
162 assert Path(image_path).name == image_name
162 Path
163 OCRResult
171 monkeypatch.setattr
174 def test_content_rules_load_missing_fields(tmp_path: Path) -> None:
176 path.write_text
176 json.dumps
178 load_content_rules
178 str
180 assert rules.required_name == 'Bright Pixel'
181 assert rules.forbidden_terms == set()
181 set
182 assert rules.required_disclaimers == set()
182 set
183 assert rules.offer_rules.required_fields == set()
183 set
186 def test_text_validator_detects_misspelled_required_name(rules_file: Path, allowed_color_image: Path) -> None:
187 load_content_rules
187 str
188 _entry
188 _entry
188 _entry
188 _entry
190 TextValidator(rules).run
190 _context
190 TextValidator
192 assert result.status == 'review_required'
193 assert {issue.type for issue in result.issues} == {'required_name_spelling'}
196 def test_text_validator_detects_forbidden_term(rules_file: Path, allowed_color_image: Path) -> None:
197 load_content_rules
197 str
198 _valid_entries
198 _entry
200 TextValidator(rules).run
200 _context
200 TextValidator
202 assert result.status == 'fail'
203 assert 'forbidden_term' in {issue.type for issue in result.issues}
206 def test_disclaimer_validator_detects_missing_required_disclaimer(rules_file: Path, allowed_color_image: Path) -> None:
210 load_content_rules
210 str
211 _entry
211 _entry
211 _entry
211 _entry
213 DisclaimerValidator(rules).run
213 _context
213 DisclaimerValidator
215 assert result.status == 'review_required'
216 assert 'required_disclaimer_missing' in {issue.type for issue in result.issues}
219 def test_offer_validator_detects_wrong_offer_text(rules_file: Path, allowed_color_image: Path) -> None:
220 load_content_rules
220 str
221 _entry
221 _entry
221 _entry
221 _entry
223 OfferValidator(rules).run
223 _context
223 OfferValidator
225 assert result.status == 'review_required'
226 assert 'offer_price_missing_or_invalid' in {issue.type for issue in result.issues}
229 def test_color_validator_detects_palette_mismatch(rules_file: Path, wrong_color_image: Path) -> None:
230 load_content_rules
230 str
232 ColorValidator(rules).run
232 _context
232 ColorValidator
232 _valid_entries
234 assert result.status == 'review_required'
235 assert 'color_palette_mismatch' in {issue.type for issue in result.issues}
238 def test_policy_validator_passes_correct_rules_image(rules_file: Path, allowed_color_image: Path) -> None:
239 PolicyValidator.from_path
239 str
241 validator.validate
242 str
244 _valid_entries
247 assert report['required_name'] == 'Bright Pixel'
248 assert report['status'] == 'pass'
249 assert report['rules_compliance_score'] == 100
250 assert report['issues'] == []
253 def test_policy_validator_fails_forbidden_competitor(rules_file: Path, allowed_color_image: Path) -> None:
254 PolicyValidator.from_path
254 str
256 validator.validate
257 str
259 _valid_entries
259 _entry
262 assert report['status'] == 'fail'
263 assert 'forbidden_term' in {issue['type'] for issue in report['issues']}
266 def test_analyze_creative_omits_policy_validation_without_rules(allowed_color_image: Path, monkeypatch: pytest.MonkeyPatch) -> None:
270 _stub_ocr
270 _valid_entries
272 analyze_creative
272 str
274 assert 'policy_validation' not in report
275 assert {'image_path', 'prompt', 'extracted_text', 'issues', 'suggestions', 'scores', 'status'} == set(report)
275 set
278 def test_analyze_creative_includes_policy_validation_with_rules(rules_file: Path, allowed_color_image: Path, monkeypatch: pytest.MonkeyPatch) -> None:
283 _stub_ocr
283 _valid_entries
285 analyze_creative
286 str
288 str
291 assert 'policy_validation' in report
292 assert report['policy_validation']['status'] == 'pass'
293 assert report['policy_validation']['rules_compliance_score'] == 100
296 def test_analyze_creative_reports_policy_offer_failure(rules_file: Path, allowed_color_image: Path, monkeypatch: pytest.MonkeyPatch) -> None:
301 _entry
301 _entry
301 _entry
301 _entry
302 _stub_ocr
304 analyze_creative
305 str
307 str
310 assert report['policy_validation']['status'] == 'review_required'
311 assert 'offer_price_missing_or_invalid' in {issue['type'] for issue in report['policy_validation']['issues']}
316 def test_mixed_approved_and_unapproved_colors_fail(tmp_path: Path) -> None:
317 _hardening_rules
318 _two_color_image
320 PolicyValidator.from_path(str(rules_path)).validate
320 PolicyValidator.from_path
320 str
321 str
323 _hardening_entries
326 assert 'color_palette_mismatch' in {issue['type'] for issue in report['issues']}
329 def test_near_teal_unapproved_color_fails_in_strict_mode(tmp_path: Path) -> None:
330 _hardening_rules
331 _two_color_image
333 PolicyValidator.from_path(str(rules_path)).validate
333 PolicyValidator.from_path
333 str
334 str
336 _hardening_entries
339 assert 'color_palette_mismatch' in {issue['type'] for issue in report['issues']}
342 def test_near_teal_unapproved_color_passes_in_tolerant_mode(tmp_path: Path) -> None:
343 _hardening_rules
344 _two_color_image
346 PolicyValidator.from_path(str(rules_path)).validate
346 PolicyValidator.from_path
346 str
347 str
349 _hardening_entries
352 assert 'color_palette_mismatch' not in {issue['type'] for issue in report['issues']}
353 assert report['status'] == 'pass'
356 def test_disclaimer_wrong_region_fails(tmp_path: Path, allowed_color_image: Path) -> None:
357 _hardening_rules
358 _hardening_entries
358 _entry
360 PolicyValidator.from_path(str(rules_path)).validate
360 PolicyValidator.from_path
360 str
361 str
366 assert 'disclaimer_placement_invalid' in {issue['type'] for issue in report['issues']}
369 def test_disclaimer_too_small_fails_legibility(tmp_path: Path, allowed_color_image: Path) -> None:
370 _hardening_rules
371 _hardening_entries
371 _entry
373 PolicyValidator.from_path(str(rules_path)).validate
373 PolicyValidator.from_path
373 str
374 str
379 assert 'disclaimer_legibility_issue' in {issue['type'] for issue in report['issues']}
382 def test_joined_forbidden_term_darkcorp_fails(tmp_path: Path, allowed_color_image: Path) -> None:
383 _hardening_rules
384 _hardening_entries
384 _entry
386 PolicyValidator.from_path(str(rules_path)).validate
386 PolicyValidator.from_path
386 str
387 str
392 assert 'forbidden_term' in {issue['type'] for issue in report['issues']}
395 def test_hyphenated_forbidden_term_dark_corp_fails(tmp_path: Path, allowed_color_image: Path) -> None:
396 _hardening_rules
397 _hardening_entries
397 _entry
399 PolicyValidator.from_path(str(rules_path)).validate
399 PolicyValidator.from_path
399 str
400 str
405 assert 'forbidden_term' in {issue['type'] for issue in report['issues']}
408 def test_secondary_text_suppressed_for_higher_priority_issue(tmp_path: Path, allowed_color_image: Path) -> None:
409 _hardening_rules
410 _hardening_entries
410 _entry
412 PolicyValidator.from_path(str(rules_path)).validate
412 PolicyValidator.from_path
412 str
413 str
419 assert 'forbidden_term' in issue_types
420 assert 'secondary_text_not_allowed' not in issue_types
423 def test_valid_rules_image_with_hardened_rules_passes(tmp_path: Path, allowed_color_image: Path) -> None:
424 _hardening_rules
426 PolicyValidator.from_path(str(rules_path)).validate
426 PolicyValidator.from_path
426 str
427 str
429 _hardening_entries
432 assert report['status'] == 'pass'
433 assert report['issues'] == []
```

## tests/test_phase3_vlm.py

Phase 3 VLM Intelligence Layer tests.

```text
3 from __future__ import annotations
5 from pathlib import Path
7 from PIL import Image
9 from tagan.core.ocr import OCRResult
10 from tagan.schemas.report_schema import ExtractedText
11 from tagan.vlm.base_vlm import BaseVLM
12 from tagan.vlm.layout_validator import LayoutValidator
13 from tagan.vlm.object_validator import ObjectValidator
14 from tagan.vlm.prompt_alignment import PromptAlignmentValidator
15 from tagan.vlm.scene_validator import SceneValidator
16 from tagan.vlm.schemas import ImageUnderstanding
17 from tagan.vlm.unified_report import build_unified_report
18 from tagan.vlm.vlm_manager import VLMManager
24 def load_model(self) -> None:
27 def analyze_image(self, image_path: str, prompt: str='') -> ImageUnderstanding:
46 def analyze_image(self, image_path: str, prompt: str='') -> ImageUnderstanding:
47 super().analyze_image
47 super
60 def _image(tmp_path: Path) -> Path:
62 Image.new('RGB', (320, 180), '#1e6678').save
62 Image.new
66 def _manager(adapter: type[BaseVLM]=FakeVLM) -> VLMManager:
67 VLMManager
68 manager.register_adapter
69 manager.register_adapter
73 def test_object_validation_detects_expected_objects(tmp_path: Path) -> None:
74 _manager().get_adapter('fake').analyze_image
74 str
74 _manager().get_adapter
74 _image
74 _manager
76 ObjectValidator().validate
76 ObjectValidator
78 assert result.score == 100
79 assert result.issues == []
82 def test_object_validation_flags_missing_objects(tmp_path: Path) -> None:
83 _manager(MismatchVLM).get_adapter('fake').analyze_image
83 str
83 _manager(MismatchVLM).get_adapter
83 _image
83 _manager
85 ObjectValidator().validate
85 ObjectValidator
87 assert result.score < 100
88 assert 'missing_object' in {issue['type'] for issue in result.issues}
91 def test_prompt_alignment_scores_matching_and_mismatched_prompts(tmp_path: Path) -> None:
92 _manager().get_adapter('fake').analyze_image
92 str
92 _manager().get_adapter
92 _image
92 _manager
94 PromptAlignmentValidator().validate
94 PromptAlignmentValidator
95 PromptAlignmentValidator().validate
95 PromptAlignmentValidator
97 assert matching.score > mismatched.score
98 assert 'prompt_mismatch' in {issue['type'] for issue in mismatched.issues}
101 def test_scene_validation_detects_context_mismatch(tmp_path: Path) -> None:
102 _manager(MismatchVLM).get_adapter('fake').analyze_image
102 str
102 _manager(MismatchVLM).get_adapter
102 _image
102 _manager
104 SceneValidator().validate
104 SceneValidator
106 assert result.score < 100
107 assert 'missing_context' in {issue['type'] for issue in result.issues}
110 def test_layout_validation_flags_dense_unbalanced_layout(tmp_path: Path) -> None:
111 _manager(MismatchVLM).get_adapter('fake').analyze_image
111 str
111 _manager(MismatchVLM).get_adapter
111 _image
111 _manager
113 LayoutValidator().validate
113 LayoutValidator
115 assert result.score < 100
116 assert {'layout_dense_text', 'layout_unbalanced', 'title_position_unclear'}.issubset({issue['type'] for issue in result.issues})
116 {'layout_dense_text', 'layout_unbalanced', 'title_position_unclear'}.issubset
121 def test_vlm_fallback_routing_threshold_and_merging(tmp_path: Path) -> None:
122 _manager
123 OCRResult
131 assert manager.should_use_vlm(weak_ocr)
131 manager.should_use_vlm
132 manager.analyze
132 str
132 _image
133 manager.merge_ocr_with_vlm
135 assert merged.engine == 'easyocr+vlm'
136 assert [entry['text'] for entry in merged.extracted_text].count('SALE 20%') == 1
136 [entry['text'] for entry in merged.extracted_text].count
139 def test_vlm_fallback_not_used_when_ocr_confident() -> None:
140 _manager
141 OCRResult
149 assert not manager.should_use_vlm(strong_ocr)
149 manager.should_use_vlm
152 def test_adapter_switching(tmp_path: Path) -> None:
153 _manager
155 manager.analyze
155 str
155 _image
156 manager.analyze
156 str
156 _image
158 assert fake['adapter'] == 'fake-vlm'
159 assert alternate['adapter'] == 'mismatch-vlm'
160 assert fake['scene'] != alternate['scene']
163 def test_unified_report_generation() -> None:
202 build_unified_report
204 assert set(report) == {'phase_1_report', 'phase_2_report', 'vlm_analysis', 'unified_summary'}
204 set
205 assert report['phase_2_report']['required_name'] == 'Bright Pixel'
206 assert 'VLM fallback used' in report['unified_summary']
```

## tests/test_phase4_auto_fix.py

Phase 4 Auto-Fix Engine tests.

```text
3 from __future__ import annotations
5 import json
6 from pathlib import Path
8 from PIL import Image, ImageChops, ImageDraw
10 from tagan import TAGAN, fix
11 from tagan.auto_fix.policy_auto_fix import PolicyAutoFix
12 from tagan.auto_fix.engine import AutoFixEngine, fix_creative
13 from tagan.auto_fix.layout import LayoutOptimizer
14 from tagan.auto_fix.output import OutputGenerator
15 from tagan.auto_fix.planner import AutoFixPlanner
16 from tagan.auto_fix.text_utils import best_text_match, infer_prompt_copy, text_present
17 from tagan.auto_fix.text_reinsertion import SmartTextReinsertion
18 from tagan.auto_fix.text_removal import SmartTextRemoval
19 from tagan.auto_fix.text_repair import TextRepairEngine
20 from tagan.runtime.system_detector import SystemCapabilityReport
23 def _image(path: Path, text: str='Frresh Start') -> Path:
24 Image.new
25 ImageDraw.Draw
26 draw.text
27 image.save
31 def _entry(text: str, confidence: float=0.96) -> dict:
39 def _broken_report(image_path: str) -> dict:
43 _entry
78 def _fixed_report(image_path: str) -> dict:
79 _broken_report
80 _entry
80 _entry
100 def _content_rules(path: Path) -> Path:
101 path.write_text
102 json.dumps
115 def _capabilities() -> SystemCapabilityReport:
116 SystemCapabilityReport
136 def test_auto_fix_planner_categorizes_phase_1_2_3_issues() -> None:
137 _broken_report
149 AutoFixPlanner().create_plan
149 AutoFixPlanner
156 assert {'Text Errors', 'Missing Disclaimer Issues', 'Layout Issues'}.issubset(categories)
156 {'Text Errors', 'Missing Disclaimer Issues', 'Layout Issues'}.issubset
157 assert any((fix['replacement_text'] == 'Fresh Start' for fix in plan['fixes']))
157 any
158 assert plan['confidence'] >= 0.8
161 def test_text_repair_splits_replacements_insertions_and_removals() -> None:
197 TextRepairEngine().repair
197 TextRepairEngine
199 assert result.replacements[0]['replacement_text'] == 'Fresh Start'
200 assert result.removals[0]['action'] == 'remove_text'
201 assert result.insertions[0]['replacement_text'] == 'Terms apply'
204 def test_policy_auto_fix_inserts_missing_disclaimer_and_formats_dates() -> None:
229 PolicyAutoFix().normalize
229 PolicyAutoFix
231 assert result[0]['replacement_text'] == 'Terms apply'
232 assert result[1]['replacement_text'].startswith('06/30/')
232 result[1]['replacement_text'].startswith
235 def test_removal_and_reinsertion_modify_image_without_resizing(tmp_path: Path) -> None:
236 _image
237 Image.open(path).convert
237 Image.open
246 _entry
251 SmartTextRemoval().remove
251 SmartTextRemoval
252 SmartTextReinsertion(LayoutOptimizer()).insert
252 SmartTextReinsertion
252 LayoutOptimizer
254 assert inserted.image.size == original.size
255 assert ImageChops.difference(original, inserted.image).getbbox() is not None
255 ImageChops.difference(original, inserted.image).getbbox
255 ImageChops.difference
256 assert inserted.applied[0]['replacement_text'] == 'Fresh Start'
259 def test_fix_creative_runs_end_to_end_with_final_validation(tmp_path: Path, monkeypatch) -> None:
263 _image
264 _content_rules
266 def fake_analyze(image_path: str, *args, **kwargs) -> dict:
267 Path
268 _fixed_report
269 _broken_report
271 monkeypatch.setattr
273 fix_creative
274 str
276 str
280 assert Path(result['fixed_image']).exists()
280 Path(result['fixed_image']).exists
280 Path
281 assert result['original_score'] == 76
282 assert result['fixed_score'] >= 94
283 assert result['confidence'] >= 0.8
284 assert result['report']['phase_4_report']['fixes_applied']
285 assert result['report']['final_validation']['status'] == 'pass'
288 def test_public_fix_alias_and_tagan_fix_use_unified_pipeline(tmp_path: Path, monkeypatch) -> None:
289 _image
291 def fake_analyze(image_path: str, *args, **kwargs) -> dict:
292 _fixed_report
292 _broken_report
292 Path
294 monkeypatch.setattr
295 fix
295 str
296 TAGAN(mode='core', capabilities=_capabilities()).fix
296 TAGAN
296 _capabilities
297 str
301 assert alias_result['fixed_image'].endswith('_tagan_fixed.png')
301 alias_result['fixed_image'].endswith
302 assert tagan_result['report']['runtime']['selected_mode'] == 'core'
305 def test_lightweight_reliability_loop_is_stable(tmp_path: Path, monkeypatch) -> None:
306 _image
306 range
308 def fake_analyze(image_path: str, *args, **kwargs) -> dict:
309 _fixed_report
309 _broken_report
309 Path
311 monkeypatch.setattr
313 fix_creative
313 str
317 assert len(results) == 10
317 len
318 assert all((result['fixed_score'] >= result['original_score'] for result in results))
318 all
319 assert sum((1 for result in results if Path(result['fixed_image']).exists())) == 10
319 sum
319 Path(result['fixed_image']).exists
319 Path
322 def test_prompt_copy_inference_and_matching_edges() -> None:
323 assert infer_prompt_copy('50% OFF Sale Ends June 30') == ['50% OFF Sale Ends June 30']
323 infer_prompt_copy
324 assert infer_prompt_copy("Make it say 'Launch Now' and keep it clean") == ['Launch Now']
324 infer_prompt_copy
325 assert infer_prompt_copy('Poster with headline "Fresh Start"') == ['Fresh Start']
325 infer_prompt_copy
326 assert infer_prompt_copy('plain background') == []
326 infer_prompt_copy
327 assert best_text_match('', [''])[1] == 1.0
327 best_text_match
328 assert best_text_match('', ['Fresh'])[1] == 0.0
328 best_text_match
329 assert best_text_match('Fresh', ['Fresh Start'])[1] == 1.0
329 best_text_match
330 assert text_present('Fresh Start', ['Fresh', 'Start'])
330 text_present
333 def test_planner_covers_prompt_policy_offer_and_unknown_branches() -> None:
335 _broken_report
337 _entry
337 _entry
356 AutoFixPlanner().create_plan
356 AutoFixPlanner
368 assert {'remove_text', 'insert_text', 'policy_correct', 'layout_adjust'}.issubset(actions)
368 {'remove_text', 'insert_text', 'policy_correct', 'layout_adjust'}.issubset
369 assert any((fix.get('replacement_text') == '$19.99' for fix in plan['fixes']))
369 any
369 fix.get
370 assert any((fix.get('replacement_text') == 'Bright Pixel' for fix in plan['fixes']))
370 any
370 fix.get
373 def test_text_repair_fallback_branches() -> None:
428 TextRepairEngine().repair
428 TextRepairEngine
430 assert result.replacements[0]['replacement_text'] == 'Fresh Start'
431 assert result.replacements[1]['replacement_text']
432 assert result.removals[0]['action'] == 'remove_text'
433 assert result.insertions[0]['replacement_text'] == 'Fresh Start'
434 assert result.layout_adjustments[0]['issue_type'] == 'layout_dense_text'
437 def test_policy_auto_fix_edge_cases() -> None:
471 PolicyAutoFix().normalize
471 PolicyAutoFix
476 assert result[0]['replacement_text'] == 'Bright Pixel'
477 assert result[1]['replacement_text'] == 'Terms apply'
478 assert result[2]['replacement_text'] == '07/05/2027'
481 def test_output_generator_scoring_edges() -> None:
493 OutputGenerator().build
493 OutputGenerator
502 OutputGenerator().build
502 OutputGenerator
512 assert result['original_score'] == 0
513 assert result['report']['phase_4_report']['issue_resolution_rate'] == 1.0
514 assert improved['fixed_score'] == 62
515 assert improved['report']['phase_4_report']['issue_resolution_rate'] == 1.0
518 def test_rendering_and_layout_edge_cases(tmp_path: Path) -> None:
519 Image.new
531 assert SmartTextRemoval().remove(image, [bad_fix]).applied == []
531 SmartTextRemoval().remove
531 SmartTextRemoval
533 LayoutOptimizer
534 optimizer.placement
540 SmartTextReinsertion(optimizer).insert
540 SmartTextReinsertion
554 assert inserted.applied[0]['bbox']
555 assert optimizer.font_size_for('Very Long Text That Must Shrink', (8, 8, 40, 22)) >= 8
555 optimizer.font_size_for
558 def test_engine_vlm_analysis_can_be_stubbed(monkeypatch) -> None:
560 def __init__(self, **kwargs) -> None:
563 def analyze(self, image_path: str, prompt: str, fallback_used: bool) -> dict:
566 monkeypatch.setattr
568 assert AutoFixEngine()._vlm_analysis(image_path='poster.png', prompt='Prompt', enabled=True, adapter='fake', real_vlm_enabled=False, model_cache_dir=None) == {'issues': [], 'adapter': 'fake', 'fallback_used': False}
568 AutoFixEngine()._vlm_analysis
568 AutoFixEngine
576 assert AutoFixEngine()._vlm_analysis(image_path='poster.png', prompt='Prompt', enabled=False, adapter=None, real_vlm_enabled=False, model_cache_dir=None) is None
576 AutoFixEngine()._vlm_analysis
576 AutoFixEngine
```

## tests/test_runtime_backend.py

CPU-first runtime backend selection tests.

```text
3 from __future__ import annotations
5 import json
6 import subprocess
7 import sys
8 from pathlib import Path
10 import pytest
11 from PIL import Image
13 import tagan.core.analyzer as analyzer_module
14 from tagan import TAGAN
15 from tagan.core.ocr import OCRResult
16 from tagan.runtime.backend_selector import select_backend
17 from tagan.runtime.system_detector import SystemCapabilityReport
18 from tagan.vlm.unified_report import build_unified_report
21 def _capabilities(*, ram_gb: float=32.0, cuda: bool=False, vram_gb: float=0.0, packages: dict[str, bool] | None=None, cached: dict[str, bool] | None=None) -> SystemCapabilityReport:
29 SystemCapabilityReport
50 def _ocr_entry(text: str='Fresh Start') -> dict:
58 def _stub_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
59 def fake_extract_text(image_path: str) -> OCRResult:
60 OCRResult
61 _ocr_entry
68 monkeypatch.setattr
71 def test_cpu_only_auto_selects_core() -> None:
72 select_backend
72 _capabilities
74 assert selection.selected_mode == 'core'
75 assert not selection.vlm_enabled
76 assert selection.adapter == 'heuristic'
79 def test_low_ram_selects_core_even_with_gpu() -> None:
80 select_backend
80 _capabilities
82 assert selection.selected_mode == 'core'
83 assert selection.fallback_reason == 'System RAM is below 16 GB; using core CPU OCR/rules backend.'
86 def test_gpu_with_8gb_vram_selects_lightweight_when_available() -> None:
87 select_backend
87 _capabilities
89 assert selection.selected_mode == 'lightweight'
90 assert selection.vlm_enabled
91 assert selection.adapter == 'florence'
94 def test_gpu_with_16gb_vram_selects_advanced_when_available() -> None:
95 select_backend
95 _capabilities
97 assert selection.selected_mode == 'advanced'
98 assert selection.vlm_enabled
99 assert selection.adapter == 'qwen'
102 def test_unavailable_requested_backend_falls_back_with_warning() -> None:
103 _capabilities
110 pytest.warns
111 TAGAN
113 assert tagan.backend.selected_mode == 'core'
114 assert not tagan.backend.vlm_enabled
117 def test_tagan_auto_works_without_vlm_dependencies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
122 Image.new('RGB', (320, 180), '#ffffff').save
122 Image.new
123 _stub_ocr
124 _capabilities
130 TAGAN
131 tagan.analyze
131 str
133 assert report['status'] in {'pass', 'review_required'}
134 assert report['runtime'] == {'requested_mode': 'auto', 'selected_mode': 'core', 'vlm_enabled': False, 'adapter': 'heuristic', 'fallback_reason': 'CUDA is unavailable; using core CPU OCR/rules backend.'}
143 def test_tagan_core_report_includes_runtime_metadata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
148 Image.new('RGB', (320, 180), '#ffffff').save
148 Image.new
149 _stub_ocr
151 TAGAN
151 _capabilities
152 tagan.analyze
152 str
154 assert report['runtime']['requested_mode'] == 'core'
155 assert report['runtime']['selected_mode'] == 'core'
156 assert not report['runtime']['vlm_enabled']
159 def test_unified_report_can_include_runtime_metadata() -> None:
168 build_unified_report
188 assert report['runtime'] == runtime
189 assert 'Runtime mode: core' in report['unified_summary']
192 def test_importing_tagan_does_not_import_heavy_vlm_modules() -> None:
197 subprocess.run
204 json.loads
205 assert loaded == {'torch': False, 'transformers': False, 'qwen_vl_utils': False}
```

