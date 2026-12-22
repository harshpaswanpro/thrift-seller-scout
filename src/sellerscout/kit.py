"""The week as files a scout can use: a visit list and a workbook with a tracker, funnel, scripts and markets."""

from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

STAGES = ["To contact", "Called", "Visited", "Agreed", "Listings checked", "First live sale", "Not now", "Shop not found"]
FUNNEL = STAGES[:6]
BLUE, GOLD = "1F3FA8", "F6B02C"

SCRIPTS = [
    (
        "Call before a visit",
        "Hello, is this {shop}? I am {name} from Zoop, a live shopping app. Are you open today, and is the owner in around {time}? I would like to show you how sellers sell by live auction. It takes ten minutes.",
        "नमस्ते, क्या यह {shop} है? मैं Zoop से {name} बोल रहा/रही हूँ। Zoop एक लाइव शॉपिंग ऐप है। क्या आज दुकान खुली है और मालिक {time} के आसपास मिलेंगे? मैं दस मिनट में दिखाना चाहता/चाहती हूँ कि लाइव बोली से माल कैसे बिकता है।",
    ),
    (
        "First WhatsApp message",
        "Hello, {name} from Zoop here. We sell fashion by live auction: buyers bid while the item is on screen. Do you have pre-loved or surplus pieces you want to clear? Can I visit on {day}? If you prefer no messages, just reply NO.",
        "नमस्ते, मैं Zoop से {name}। हमारे ऐप पर कपड़े और जूते लाइव बोली से बिकते हैं। क्या आपके पास पुराना या सरप्लस माल है जो निकालना है? क्या मैं {day} को आ सकता/सकती हूँ? मैसेज नहीं चाहिए तो बस NO लिख दें।",
    ),
    (
        "At the counter",
        "Show me the ten pieces that have waited longest. Let us price three of them for a first auction, and you decide the lowest bid you will accept.",
        "वे दस पीस दिखाइए जो सबसे ज़्यादा समय से पड़े हैं। उनमें से तीन का दाम पहली बोली के लिए तय करते हैं। सबसे कम कितने में देना है, यह आप तय करेंगे।",
    ),
    (
        "Follow-up after two days",
        "Hello, {name} from Zoop. You asked for time to think. Shall I come on {day} with one finished listing of your own piece, so that you can see it before you decide?",
        "नमस्ते, Zoop से {name}। आपने सोचने का समय माँगा था। क्या मैं {day} को आपके ही एक पीस की तैयार लिस्टिंग लेकर आऊँ, ताकि आप देखकर फ़ैसला करें?",
    ),
]


def visit_list(week: list[dict], table: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for day in week:
        rows = table.iloc[day["rows"]].copy()
        rows["stop"] = rows["market"].map({m: i + 1 for i, m in enumerate(day["markets"])})
        rows = rows.sort_values(["stop", "rate", "name"], ascending=[True, False, True])
        parts.append(rows.assign(day=day["day"], order=np.arange(1, len(rows) + 1)))
    out = pd.concat(parts)
    out["first_step"] = np.where(out["call_first"], "Call, then visit", "Visit")
    out["map"] = "https://www.google.com/maps/search/?api=1&query=" + out["lat"].astype(str) + "%2C" + out["lon"].astype(str)
    return out[["day", "order", "stop", "market", "name", "kind", "first_step", "confidence", "map"]].reset_index(drop=True)


def _head(ws, titles: list[str], widths: list[int]) -> None:
    ws.append(titles)
    for i, width in enumerate(widths, 1):
        cell = ws.cell(ws.max_row, i)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=BLUE)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = width


def workbook(path: Path, visits: pd.DataFrame, week: list[dict], markets: pd.DataFrame, counts: pd.Series) -> None:
    book = Workbook()
    ws = book.active
    ws.title = "Tracker"
    _head(
        ws,
        ["Day", "No.", "Market", "Shop", "Sells", "First step", "Sure it exists", "Map", "Stage", "Last contact", "Next step", "Notes"],
        [7, 6, 24, 38, 10, 16, 11, 9, 17, 13, 26, 34],
    )
    for r in visits.itertuples(index=False):
        # a leading ' = + - @ in a shop name must stay text, never a formula
        ws.append([r.day, r.order, r.market, None, r.kind, r.first_step, r.confidence, "Open", STAGES[0]])
        n = ws.max_row
        name = ws.cell(n, 4)
        name.value, name.data_type = r.name, "s"
        ws.cell(n, 7).number_format = "0%"
        link = ws.cell(n, 8)
        link.hyperlink, link.font = r.map, Font(color="1155CC", underline="single")
        ws.cell(n, 10).number_format = "dd mmm yyyy"
    last = ws.max_row
    pick = DataValidation(type="list", formula1='"' + ",".join(STAGES) + '"', allow_blank=False)
    ws.add_data_validation(pick)
    pick.add(f"I2:I{last}")
    ws.conditional_formatting.add(
        f"A2:L{last}",
        FormulaRule(formula=['OR($I2="Agreed",$I2="Listings checked",$I2="First live sale")'], fill=PatternFill("solid", bgColor="CFEFD9")),
    )
    ws.conditional_formatting.add(f"A2:L{last}", FormulaRule(formula=['OR($I2="Not now",$I2="Shop not found")'], font=Font(color="8A8A8A")))
    ws.freeze_panes, ws.auto_filter.ref = "E2", f"A1:L{last}"

    fs = book.create_sheet("Funnel")
    _head(fs, ["Stage", "Shops that got this far", "Share of the step before"], [26, 24, 26])
    for i, stage in enumerate(FUNNEL):
        row = i + 2
        got = "+".join(f'COUNTIF(Tracker!$I$2:$I${last},"{s}")' for s in FUNNEL[i:])
        fs.append([stage, f"={got}", None if i == 0 else f'=IF(B{row - 1}=0,"",B{row}/B{row - 1})'])
        fs.cell(row, 3).number_format = "0%"
    fs.append([])
    fs.append(["Not now", f'=COUNTIF(Tracker!$I$2:$I${last},"Not now")'])
    fs.append(["Shop not found", f'=COUNTIF(Tracker!$I$2:$I${last},"Shop not found")'])

    sc = book.create_sheet("Scripts")
    _head(sc, ["When", "English", "Hindi"], [24, 70, 70])
    for row in SCRIPTS:
        sc.append(row)
        for cell in sc[sc.max_row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    ms = book.create_sheet("Markets")
    _head(ms, ["Market", "Shops on the map", "Weekly closing day", "Used clothes reported", "Days in this plan"], [28, 18, 20, 22, 22])
    for m in markets.itertuples():
        days = ", ".join(d["day"] for d in week if m.name in d["markets"])
        ms.append([m.name, int(counts.get(m.name, 0)), "Ask first" if m.closed == "unknown" else m.closed, "Yes" if m.used else "", days])
        if days:
            ms.cell(ms.max_row, 1).fill = PatternFill("solid", fgColor=GOLD)
    book.save(path)
