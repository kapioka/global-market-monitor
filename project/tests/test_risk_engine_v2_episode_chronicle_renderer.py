from __future__ import annotations

from project.risk_engine_v2_episode_chronicle_renderer import render_episode_chronicle_html
from project.tests.test_risk_engine_v2_episode_chronicle import _build


def test_renderer_embeds_offline_accessible_workspace() -> None:
    payload = _build()
    html = render_episode_chronicle_html(payload)

    assert 'data-generation-id="aaaaaaaaaaaaaaaa"' in html
    assert "市場警戒年代記" in html
    assert 'id="episode-index"' in html
    assert 'id="episode-chart"' in html
    assert 'id="series-controls"' in html
    assert 'id="series-readout"' in html
    assert "comparisonSeries(item)" in html
    assert "slice(0,5)" in html
    assert "state.visibleSeries" in html
    assert "開始値=100" in html
    assert 'aria-label="証拠と評価"' in html
    assert "prefers-reduced-motion" in html
    assert "overflow-y:scroll" in html
    assert "scrollbar-gutter:stable" in html
    assert ".workspace::-webkit-scrollbar { width:0; height:0; }" in html
    assert "scrollbar-width:none" in html
    assert "overflow-x:auto; overflow-y:hidden" in html
    assert ".tabs::-webkit-scrollbar { height:10px; }" in html
    assert "recentTabs.scrollLeft+=event.deltaY" in html
    assert "{passive:false}" in html
    assert 'aria-label="エピソード一覧（縦スクロール）"' in html
    assert "list.querySelector('.episode-item.active')?.scrollIntoView({block:'nearest'});" in html
    assert 'target="_blank"' not in html
    assert "http://" not in html.lower()
    assert "https://" not in html.lower()
    assert "cdn" not in html.lower()


def test_renderer_escapes_embedded_script_termination() -> None:
    payload = _build()
    payload["episodes"][0]["title"] = "</script><script>bad()</script>"
    html = render_episode_chronicle_html(payload)

    assert "</script><script>bad()" not in html
    assert "\\u003c/script\\u003e" in html


def test_renderer_escapes_metadata_outside_embedded_json() -> None:
    payload = _build()
    payload["generation_id"] = 'fixture" onmouseover="bad()'
    payload["generated_at"] = "${bad()}`</script><script>bad()</script>"

    html = render_episode_chronicle_html(payload)

    assert 'data-generation-id="fixture&quot; onmouseover=&quot;bad()"' in html
    assert "__GENERATED_AT__" not in html
    assert "生成 ${String(DATA.generated_at || '-')}" in html
    assert "${bad()}`</script><script>bad()" not in html
    assert "\\u003c/script\\u003e" in html



def test_renderer_shows_vertical_mobile_chronology_and_observation_dates() -> None:
    html = render_episode_chronicle_html(_build())
    mobile_style = html.split("@media (max-width:767px) {", 1)[1].split(
        "@media (prefers-reduced-motion:reduce)", 1
    )[0]
    assert ".narrative { grid-auto-flow:row;" in mobile_style
    assert "grid-auto-columns:75vw" not in mobile_style
    assert "value == null ? NaN : Number(value)" in html
    assert "if(!values.length) return;" in html
    assert "観測日 —" in html
    assert "表示日" in html
    assert "出典（内部識別子）" in html
    assert "再構成した過去の価格" in html
