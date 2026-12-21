"""Render a Report as a sourced Markdown due-diligence memo."""
from __future__ import annotations

from datetime import datetime, timezone

from .analyze import Report
from .client import CoinGeckoClient


def _esc(value) -> str:
    """Escape upstream-controlled text for Markdown/HTML contexts."""
    text = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace("\\", "\\\\")
    for ch in "`*_{}[]()#+-.!|":
        text = text.replace(ch, "\\" + ch)
    return text.replace("\n", " ").replace("\r", " ")


def render_memo(rep: Report, client: CoinGeckoClient) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = []
    lines.append(f"# Token due-diligence memo: {_esc(rep.name)} ({_esc(rep.symbol)})")
    lines.append("")
    lines.append(f"- Query: `{rep.query}`")
    if rep.mint:
        lines.append(f"- Solana mint: `{rep.mint}`")
    if rep.coin_id:
        lines.append(f"- CoinGecko id: `{rep.coin_id}`")
    lines.append(f"- Generated: {now}")
    lines.append("")
    score = "n/a" if rep.risk_score is None else f"{rep.risk_score}/100"
    lines.append(f"## Verdict: {rep.verdict} (risk score {score})")
    lines.append("")
    lines.append(f"Coverage: {rep.checks_run} of {rep.checks_possible} checks ran "
                 "on retrieved data. Missing checks are listed under Unknowns, "
                 "never scored as safe.")
    lines.append("")
    ident = rep.identity or {}
    if ident:
        lines.append("## Identity (from the CoinGecko coin record)")
        lines.append("")
        logo = (ident.get("logo") or {}).get("large") or (ident.get("logo") or {}).get("small")
        if logo:
            lines.append(f"![{_esc(rep.name)} logo]({logo})")
            lines.append("")
        if ident.get("website"):
            lines.append(f"- Official website: {ident['website']}")
        else:
            lines.append("- Official website: not listed on CoinGecko")
        for soc in ident.get("socials") or []:
            handle = f" ({soc['handle']})" if soc.get("handle") else ""
            lines.append(f"- {soc['label']}{handle}: {soc['url']}")
        if not ident.get("socials"):
            lines.append("- Social channels: none listed on CoinGecko")
        if ident.get("categories"):
            lines.append(f"- Categories: {', '.join(_esc(c) for c in ident['categories'])}")
        if ident.get("genesis_date"):
            lines.append(f"- Genesis date: {ident['genesis_date']}")
        if ident.get("market_cap_rank") is not None:
            lines.append(f"- Market cap rank: #{ident['market_cap_rank']}")
        for chain, contract in (ident.get("platforms") or {}).items():
            lines.append(f"- Contract ({chain}): `{contract}`")
        if ident.get("description"):
            lines.append(f"- Description: {_esc(ident['description'])}")
        for f in ident.get("findings") or []:
            mark = "ok" if f["level"] == "positive" else "warning"
            lines.append(f"- Identity check [{mark}]: {f['message']}")
        lines.append("")
    if rep.score_breakdown:
        lines.append("## Risk score breakdown (points per rule)")
        lines.append("")
        for entry in rep.score_breakdown:
            lines.append(f"- {entry['rule']}: +{entry['points']}")
        total = sum(e["points"] for e in rep.score_breakdown)
        if rep.risk_score is not None and total > rep.risk_score:
            lines.append(f"- total {total}, capped at {rep.risk_score}/100")
        else:
            lines.append(f"- total: {total}/100")
        lines.append("")
    lines.append("## Figures (each tied to its endpoint)")
    lines.append("")
    if rep.metrics:
        lines.append("| Metric | Value | Source endpoint |")
        lines.append("|---|---|---|")
        for m in rep.metrics:
            lines.append(f"| {m.label} | {m.value} | {m.source} |")
    else:
        lines.append("No figures could be retrieved.")
    lines.append("")
    lines.append("## Red flags")
    lines.append("")
    lines.extend([f"- {f}" for f in rep.red_flags] or ["- none triggered by available data"])
    lines.append("")
    lines.append("## Positive signals")
    lines.append("")
    lines.extend([f"- {p}" for p in rep.positives] or ["- none recorded"])
    lines.append("")
    if rep.comparables:
        lines.append("## Same-category comparables (category_markets)")
        lines.append("")
        lines.extend([f"- {c}" for c in rep.comparables])
        lines.append("")
    lines.append("## Unknowns (not established by the data retrieved)")
    lines.append("")
    lines.extend([f"- {u}" for u in rep.unknowns] or ["- none"])
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    for r in client.provenance:
        status = r.status if r.status is not None else "no response"
        lines.append(f"- `{r.name}`: {r.url} -> {status}" + (f" ({r.error})" if r.error else ""))
    lines.append("")
    lines.append("---")
    lines.append("Data powered by CoinGecko (https://www.coingecko.com); "
                 "on-chain data powered by CoinGecko API. This memo is "
                 "research tooling output, not financial advice. Risk scoring "
                 "is a transparent rule set over the figures above; it does "
                 "not audit the token's program code, mint/freeze authorities "
                 "beyond what the listed endpoints return, or off-chain claims.")
    lines.append("")
    return "\n".join(lines)
