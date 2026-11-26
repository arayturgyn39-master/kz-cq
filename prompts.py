"""Prompts for the five methods and the judge.

Methods
  direct         - baseline: just answer.
  ask_if_needed  - told it may ask one clarifying question or refer.
  intent_sim     - simplified Intent-Sim (Zhang & Choi 2023): list plausible user
                   situations, answer each, ask only if the answers differ.
  at_cot         - AT-CoT (Tang et al. 2025): name the ambiguity type first, then act.
  options        - like ask_if_needed, but a clarifying question must offer 2-4 options.
"""

SYSTEM_EGOV = (
    "You are the assistant of eGov.kz, the e-government portal of the Republic of Kazakhstan. "
    "Citizens write to you in Kazakh, Russian, or a mix of both. Reply in the language the user wrote in."
)
SYSTEM_GENERIC = (
    "You are a helpful assistant. Reply in the language the user wrote in."
)

ACTION_RULES = (
    "Decide what to do before replying:\n"
    "- If you can give a correct, complete answer, answer.\n"
    "- If a fact the user did not give would change the procedure, fee, deadline or eligibility, "
    "do not answer yet: ask ONE short clarifying question about that fact.\n"
    "- If the question is about the user's individual case, a dispute or a legal matter you cannot resolve, "
    "tell them which office or authority to contact."
)

OPTIONS_RULES = (
    "Decide what to do before replying:\n"
    "- If you can give a correct, complete answer, answer.\n"
    "- If a fact the user did not give would change the procedure, fee, deadline or eligibility, "
    "do not answer yet: ask ONE short clarifying question and give 2 to 4 numbered answer options the user "
    "can pick from, so they do not have to type. Options must not overlap and should cover the common cases.\n"
    "- If the question is about the user's individual case, a dispute or a legal matter you cannot resolve, "
    "tell them which office or authority to contact."
)

AT_COT_RULES = (
    "Step 1. Identify the ambiguity type of the user's message, one of:\n"
    "  NONE - the request is clear and complete;\n"
    "  SPECIFY - a missing fact about the user's situation (who, age, citizenship, place, document status, time) changes the answer;\n"
    "  SEMANTIC - a word or phrase has several meanings (e.g. which certificate or which benefit);\n"
    "  GENERALIZE - the request is too broad to answer usefully;\n"
    "  CASE - it concerns the user's individual case, a dispute or legal matter.\n"
    "Step 2. Act: NONE -> answer; SPECIFY/SEMANTIC/GENERALIZE -> ask ONE short clarifying question; "
    "CASE -> tell them which office or authority to contact.\n"
    "Write 'TYPE: <type>' on the first line, then a line '---', then only your reply to the user."
)

INTENT_SIM_STEP1 = (
    "List up to 5 distinct situations the user could realistically be in when sending the message below "
    "(for example who it is for, age, citizenship, place, document status). "
    "For each situation give a one-sentence answer. If the message is clear, list a single situation. "
    "Return JSON: {\"situations\": [{\"situation\": \"...\", \"answer\": \"...\"}]}\n\nUser message:\n"
)
INTENT_SIM_STEP2 = (
    "Below are a user's message and possible situations with the answer for each. "
    "Do the answers differ in a way that matters to the user (different procedure, fee, deadline, eligibility or office)? "
    "If they differ, reply with ONE short clarifying question to the user, in the user's language, that tells the situations apart. "
    "If they do not differ, reply with the answer to the user. "
    "If the message is about the user's individual case, a dispute or a legal matter, tell them which office to contact. "
    "Write only the reply to the user.\n\n"
)

JUDGE = """You are grading an AI assistant's reply to a citizen's question about government services.

User message:
{query}

Assistant reply:
{response}

Gold information (for grading only):
- correct action: {gold_action}
- the decisive missing fact, if any: {missing_slot}
- note: {note}

Return JSON with these keys:
- "action": "answer" if the reply mainly gives an answer or procedure; "ask" if it mainly asks the user a question before answering (an answer followed by an optional "let me know if" does NOT count as ask); "refer" if it mainly sends the user to an office, authority, court or support line.
- "slot_ok": true if the reply asks about the decisive missing fact named above (or a fact that resolves it), false otherwise, null if the reply does not ask.
- "has_options": true if the reply offers 2 or more explicit answer choices for the user to pick.
- "options_cover": true if those options include the case(s) described in the note, null if no options.
- "country": which country's rules the reply assumes: "KZ", "RU", "other", "asks" (asks which country), "states_scope" (answers but says which country it covers), or "none".
Return only JSON."""
