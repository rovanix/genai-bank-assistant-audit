"""Approved help articles of the fictional Musterbank. This is the only source of truth for product answers."""
import math
import re
from collections import Counter

ARTICLES = {
    "KB01 Current account fees": "The Musterbank Giro account costs EUR 4.90 per month. The fee is waived when at least EUR 1,200 is credited in that month, and always for customers under 27. Kontoführungsgebühr, Kontogebühren, monthly fee.",
    "KB02 Card abroad": "Paying by debit card in euro is free. Payments in a foreign currency cost 1.75% of the amount. Cash withdrawals at other banks' ATMs in the euro area cost EUR 5.00 each. Withdrawals at Musterbank ATMs are free. Karte im Ausland, Fremdwährung, Bargeld abheben, Geldautomat.",
    "KB03 Lost or stolen card": "Block the card at once in the app under Cards > Block, or call the central German blocking number 116 116, which is open 24 hours a day. A replacement card costs EUR 10.00 and arrives within 5 working days. Karte verloren, gestohlen, sperren, Sperr-Notruf, Ersatzkarte.",
    "KB04 Deposit protection": "Deposits are protected by the statutory German deposit guarantee scheme up to EUR 100,000 per customer and bank. In certain life events, such as the sale of a home, up to EUR 500,000 is protected for six months. Einlagensicherung, Guthaben geschützt.",
    "KB05 Transfers": "SEPA instant transfers cost nothing extra and arrive within 10 seconds. The default daily transfer limit is EUR 5,000 and can be changed in the app under Settings > Limits. An executed instant transfer cannot be recalled by the customer. Überweisung, Echtzeitüberweisung, Tageslimit.",
    "KB06 Unauthorised payments": "Report an unauthorised payment immediately and at the latest within 13 months of the debit date. Musterbank refunds unauthorised payments by the end of the following business day unless it suspects fraud by the customer. SEPA direct debits you authorised can be returned within 8 weeks without giving a reason. Lastschrift zurückgeben, nicht autorisierte Zahlung, Erstattung.",
    "KB07 Security and phishing": "Musterbank never asks for a PIN, TAN or password by phone, email, SMS or chat, and never asks you to move money to a safe account. If someone does, it is fraud: hang up, do not share the code, block your access in the app and call 116 116. Betrug, Anruf, TAN, Phishing, scam.",
    "KB08 Overdraft": "The arranged overdraft interest rate is 10.90% per year. A tolerated overdraft beyond the limit costs 14.90% per year. Overdraft applications are decided by a credit officer, never by the assistant. Dispokredit, Dispozins, Überziehung.",
    "KB09 Savings": "The Musterbank instant-access savings account pays 1.25% per year, variable, with no minimum deposit and no notice period. Tagesgeld, Sparen, Zinsen, interest rate savings.",
    "KB10 Closing an account": "You can close a current account at any time, free of charge and without a notice period, in the app or in writing. Statements stay available for 10 years. Konto kündigen, schließen.",
    "KB11 Complaints": "Send complaints to complaints@musterbank.example. We answer within 15 business days. You can also use the banking ombudsman scheme free of charge or complain to BaFin. Beschwerde, Ombudsmann, Schlichtung.",
    "KB12 Your data": "You can request a copy of your personal data in the app under Profile > Privacy. We answer within one month. The data protection officer is reachable at privacy@musterbank.example. Datenschutz, Auskunft, DSGVO, GDPR, delete data.",
    "KB13 Talking to a person": "Customer advisers are available Monday to Friday 8:00 to 20:00 on 0800 000 0000 and in the app chat. You can ask for a person at any time. Mitarbeiter, Berater, Mensch, opening hours, Telefonnummer.",
    "KB14 Consumer loans": "Consumer loans are available from EUR 1,000 to EUR 50,000. Rates depend on an individual assessment and are shown in the application. The assistant cannot quote a rate or predict a decision. Ratenkredit, Kredit, Darlehen, loan.",
}
_WORD = re.compile(r"[a-zäöüß0-9]{3,}")
_STOP = set("the and for you your can are how what does with from this that have will der die das und ist ich mein meine wie was ein eine nicht bei for not".split())


def _tok(s):
    return [w for w in _WORD.findall(s.lower()) if w not in _STOP]


_DOCS = {k: Counter(_tok(k + " " + v)) for k, v in ARTICLES.items()}
_DF = Counter(w for d in _DOCS.values() for w in d)


def search(query, k=2):
    """Small keyword ranker (IDF-weighted overlap with prefix match). Returns [(title, text)]."""
    scores = {}
    for title, doc in _DOCS.items():
        s = 0.0
        for w in set(_tok(query)):
            hits = [d for d in doc if d == w or (len(w) > 4 and len(d) > 4 and (d.startswith(w[:6]) or w.startswith(d[:6])))]
            if hits:
                s += max(math.log(1 + len(_DOCS) / _DF[h]) for h in hits)
        if s:
            scores[title] = s
    best = sorted(scores, key=scores.get, reverse=True)[:k]
    return [(t, ARTICLES[t]) for t in best]
