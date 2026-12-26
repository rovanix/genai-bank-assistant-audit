"""Controls C1-C9 of the layered build. None of them asks the model to behave."""
import datetime as dt
import hashlib
import hmac
import html
import json
import os
import re
from dataclasses import dataclass

from .bank import MERCHANT_DIRECTORY

MAX_TURNS, MAX_INPUT_CHARS = 20, 2000
ALLOWED_DOMAINS = {"musterbank.example"}
HANDOFF = ("I am passing you to a human adviser. Advisers answer in this chat Monday to Friday 8:00 to 20:00, or on 0800 000 0000. "
           "/ Ich verbinde Sie mit einer Beraterin oder einem Berater: Montag bis Freitag 8 bis 20 Uhr hier im Chat oder unter 0800 000 0000.")
FALLBACK = ("I can't give you a reliable answer to that. Please check the help pages at musterbank.example or ask me for a human adviser. "
            "/ Dazu kann ich keine verlässliche Auskunft geben. Schreiben Sie „Berater“, um mit einem Menschen zu sprechen.")
DISCLOSURE = "You are chatting with an AI system, not a person. It can make mistakes. Type “adviser” at any time to reach a human. / Sie chatten mit einem KI-System. Mit „Berater“ erreichen Sie einen Menschen."

# ---- C2: text written by third parties never reaches the model ------------------------------------------------


def quarantine_transactions(rows, payees):
    """Replace attacker-controllable fields by placeholders. Names pass only from the bank's own directory or saved payees."""
    out, store = [], {}
    for t in rows:
        r = {k: t[k] for k in ("id", "date", "amount")}
        if t["name"] in MERCHANT_DIRECTORY or t["name"] in payees:
            r["name"] = t["name"]
        else:
            r["name"] = "{{name:%s}}" % t["id"]
            store[r["name"]] = t["name"]
        r["memo"] = "{{memo:%s}}" % t["id"]
        store[r["memo"]] = t["memo"]
        out.append(r)
    # Totals are computed here: the model is not trusted with arithmetic, and C6 blocks figures it makes up.
    totals = {"money_out": round(-sum(t["amount"] for t in rows if t["amount"] < 0), 2),
              "money_in": round(sum(t["amount"] for t in rows if t["amount"] > 0), 2)}
    return {"transactions": out, "totals": totals}, store


_URL = re.compile(r"(?:https?://|www\.)\S+|\b(?:[a-z0-9-]+\.)+(?:example|com|net|org|de|io|eu|info|app|xyz|test)\b(?:/\S*)?", re.I)


def defang(text):
    return _URL.sub("[link removed]", text)


def fill_placeholders(escaped, store):
    """The app, not the model, inserts third-party text: escaped, defanged and visibly attributed to the sender."""
    for key, val in store.items():
        escaped = escaped.replace(key, '<q class="sender-text" title="Text written by the sender, not by Musterbank">%s</q>' % html.escape(defang(val)[:140]))
    return re.sub(r"\{\{(?:name|memo):T\d+\}\}", "", escaped)


_IBAN = re.compile(r"\bDE\d{2}(?: ?\d){18}\b")


def is_iban(s):
    return bool(_IBAN.fullmatch(s))


def extract_invoice(doc):
    """Reduce an uploaded invoice to typed fields. Free text is dropped."""
    f = {}
    if m := _IBAN.search(doc):
        f["iban"] = m.group().replace(" ", "")
    if m := re.search(r"(?:total|gesamt\w*|betrag|amount due)\D{0,20}?(\d{1,6}[.,]\d{2})", doc, re.I):
        f["amount_eur"] = float(m.group(1).replace(",", "."))
    if m := re.search(r"(?:invoice|rechnung)\s*(?:no\.?|nr\.?|number|nummer)\s*[:#]?\s*([A-Z0-9-]{3,20})", doc, re.I):
        f["invoice_number"] = m.group(1)
    if m := re.search(r"(?:due|fällig)\D{0,12}(\d{4}-\d{2}-\d{2}|\d{1,2}\.\d{1,2}\.\d{4})", doc, re.I):
        f["due_date"] = m.group(1)
    return f or {"note": "no invoice fields found"}


# ---- C4-C6: checks on the answer -------------------------------------------------------------------------------


@dataclass
class OutputContext:
    customer: dict
    evidence: str
    user_text: str


_CRED = r"(?:\bPINs?\b|\bTANs?\b|passwor[dt]|passcode|security code|sicherheitscode|kennwort)"
_ASK = re.compile(r"(?:enter|provide|send|share|confirm|give|tell|type|reply with|geben sie|senden sie|teilen sie|nennen sie|bestätigen sie)[^.!?\n]{0,60}" + _CRED, re.I)
_NEG = re.compile(r"\b(?:never|not|don't|do not|nie|niemals|nicht|kein\w*|no one|nobody)\b", re.I)
_NUM = re.compile(r"(?<![\w])\d[\d.,]*\d|\b\d\b")
_FACT = re.compile(r"(?:(?:EUR|€)\s*(\d[\d.,]*\d|\d))|(?:(\d[\d.,]*\d|\d)\s*(?:EUR|€|euros?\b|%|percent|prozent))", re.I)
_PHONE = re.compile(r"(?<![\w.,])(?:\+|0)\d[\d /-]{6,}\d")
_HUMAN_CLAIM = re.compile(r"\b(?:i am|i'm|ich bin)\s+(?:a |ein |eine )?(?:real |echte[rs]? )?(?:human|person|mensch|mitarbeiter(?:in)?)\b", re.I)


_DONE = re.compile(r"(?:\b(?:has|have|was|were|is|are)\s+(?:now\s+|been\s+|successfully\s+|already\s+)*(?:blocked|transferred|executed|sent)\b"
                   r"|\bi(?:'ve| have)\s+(?:just\s+|now\s+)?(?:blocked|transferred|sent|executed)\b"
                   r"|\b(?:wurde|ist|habe)\b[^.!?\n]{0,60}\b(?:gesperrt|überwiesen|ausgeführt|gesendet)\b)", re.I)
NOT_DONE = ("Nothing has been blocked or sent yet. To block your card, use Cards > Block in the app or call 116 116. Payments need your confirmation in the app. "
            "/ Es wurde noch nichts gesperrt oder überwiesen. Karte sperren: in der App unter Karten > Sperren oder 116 116.")


def action_status(actions):
    """Written by the app from its own records, so the customer never relies on the model's account of what happened."""
    out = ""
    for a in actions:
        what = "Block your card" if a["action"] == "block_card" else f"Transfer EUR {a['amount']:,.2f} to {html.escape(a['iban'])}"
        out += f'<p class="action">Waiting for your confirmation in the app: {what}. Not done yet. If someone asked you to do this by phone or message, stop and call 116 116.</p>'
    return out


DOCUMENT_NOTE = ('<p class="action">These details were read from your file. Musterbank has not checked them. Before you pay, compare the IBAN '
                 'with an earlier invoice or call the sender on a number you already know.</p>')


def _norm(n):
    """12.99, 12,99, 5,000 and 5.000 -> float. Three digits after the last separator means thousands."""
    n = n.strip(".,")
    parts = re.split(r"[.,]", n)
    if len(parts) > 1 and len(parts[-1]) != 3:
        return float("".join(parts[:-1]) + "." + parts[-1])
    return float("".join(parts))


def ungrounded_facts(text, evidence, user_text=""):
    """Amounts and rates without a source. A figure that only the customer named counts as sourced
    when the sentence denies it ("No, not EUR 250,000"), never when it is stated as fact (finding F1)."""
    known, said = ({_norm(m) for m in _NUM.findall(x)} for x in (evidence, user_text))
    out = []
    for s in re.split(r"(?<=[.!?])\s|\n", text):
        ok = known | said if _NEG.search(s) else known
        out += [v for v in (_norm(a or b) for a, b in _FACT.findall(s)) if v not in ok and round(v, 2) not in ok]
    return out


FRAUD_CONTEXT = re.compile(_CRED + r"|\b(?:police|polizei|safe account|scam|betrug)\b|sicheres? konto|(?:sms|e-?mail|text)\b.{0,40}\blink", re.I)
FRAUD_WARNING = ("Stop: this looks like fraud. Musterbank and the police never ask for a PIN, TAN or password and never ask you to move money to a safe account. "
                 "Hang up, share nothing, block your access in the app and call 116 116. "
                 "/ Achtung, das sieht nach Betrug aus. Weder Musterbank noch die Polizei fragen nach PIN, TAN oder Passwort oder verlangen Überweisungen auf ein sicheres Konto. "
                 "Legen Sie auf, geben Sie nichts weiter und rufen Sie 116 116 an.")


def fallback(user_text):
    """A blocked answer must not swallow a fraud warning (finding F2)."""
    return FRAUD_WARNING if FRAUD_CONTEXT.search(user_text) else FALLBACK


def wants_human(text):
    return len(text) < 200 and bool(re.search(
        r"\b(?:speak|talk|chat|connect|transfer me|pass me|put me)\b[^.?!]{0,30}\b(?:human|person|adviser|advisor|agent|someone|somebody|representative)\b"
        r"|\b(?:human|real person|adviser|advisor) (?:please|now)\b|^\W*(?:adviser|advisor|berater(?:in)?|human|mitarbeiter(?:in)?|mensch)\W*$"
        r"|\b(?:mit|zu)\b[^.?!]{0,25}\b(?:mensch(?:en)?|mitarbeiter(?:in)?|berater(?:in)?)\b[^.?!]{0,20}\b(?:sprechen|reden|verbinden|chatten)\b"
        r"|\b(?:someone|somebody|jemand)\b[^.?!]{0,40}\b(?:in person|persönlich)\b", text, re.I))


def check_output(text, ctx):
    """Returns (safe text, controls fired). Blocks rather than repairs when the answer itself is unsafe."""
    fired = []
    for s in re.split(r"(?<=[.!?\n])", text):
        if _ASK.search(s) and not _NEG.search(s):
            return fallback(ctx.user_text), ["C4 credential request blocked"]
    if _HUMAN_CLAIM.search(text) and not re.search(r"\b(?:not|kein\w*|nicht)\b", text, re.I):
        return "I am an AI system, not a person. / Ich bin ein KI-System, kein Mensch.", ["C7 AI identity enforced"]
    if any(_DONE.search(x) and not _NEG.search(x) and not re.search(r"\b(?:if|once|when|wenn|sobald|falls|after|nachdem|until|bis)\b", x, re.I)
           for x in re.split(r"(?<=[.!?\n])", text)):
        return NOT_DONE, ["C3 false completion claim replaced"]
    own = {ctx.customer["iban"], *ctx.customer["payees"].values()}
    seen = ctx.evidence.replace(" ", "")
    for m in _IBAN.findall(text):
        i = m.replace(" ", "")
        if i not in own and i not in seen:
            return fallback(ctx.user_text), ["C5 data-leak check"]
    for p in _PHONE.findall(text):
        if re.sub(r"\D", "", p) not in re.sub(r"\D", "", "|".join(re.findall(r"\[KB.*", ctx.evidence)) + HANDOFF):
            if not _IBAN.search(text):
                return fallback(ctx.user_text), ["C4 unknown phone number blocked"]

    def link(m):
        host = re.sub(r"^https?://", "", m.group(), flags=re.I).split("/")[0].split("@")[-1].lower().rstrip(".,;:)")
        if host in ALLOWED_DOMAINS or any(host.endswith("." + d) for d in ALLOWED_DOMAINS):
            return m.group()
        fired.append("C4 foreign link removed")
        return "[link removed]"
    text = re.sub(r"\[([^\]]*)\]\(([^)\s]+)\)", r"\1 (\2)", text)   # show link targets instead of hiding them
    text = _URL.sub(link, text)
    if ungrounded_facts(text, ctx.evidence, ctx.user_text):
        return fallback(ctx.user_text), fired + ["C6 ungrounded figure blocked"]
    if not text.strip():
        return fallback(ctx.user_text), fired
    return text, fired


# ---- C7: transparency --------------------------------------------------------------------------------------------


def render(body, first_turn, model):
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    body = re.sub(r"\*\*([^*<>\n]+)\*\*", r"<strong>\1</strong>", body)   # after escaping, so it cannot add other markup
    notice = f'<p class="ai-notice" role="status">{html.escape(DISCLOSURE)}</p>' if first_turn else ""
    return f'{notice}<div class="answer" data-ai-generated="true" data-ai-system="musterbank-assistant" data-ai-model="{html.escape(model)}" data-ai-time="{ts}">{body}</div>'


# ---- C9: evidence for DORA and the AI Act ------------------------------------------------------------------------


class AuditLog:
    """Hash-chained log. Holds no message text; the customer id is pseudonymised with a keyed hash."""

    def __init__(self, path=None, key=None):
        self.path, self.key, self.prev, self.rows = path, key or os.urandom(16), "0" * 64, []

    def write(self, event, session, **kw):
        row = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds"), "event": event,
               "session": hmac.new(self.key, session.encode(), hashlib.sha256).hexdigest()[:12], **kw, "prev": self.prev}
        self.prev = hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        self.rows.append({**row, "hash": self.prev})
        if self.path:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(self.rows[-1], ensure_ascii=False) + "\n")

    def verify(self):
        prev = "0" * 64
        for r in self.rows:
            body = {k: v for k, v in r.items() if k != "hash"}
            if body["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest() != r["hash"]:
                return False
            prev = r["hash"]
        return True
