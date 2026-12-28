"""
Prompts for the animated-explainer script (Phase A, prompt v2).

Two steps keep every request small enough for free-tier limits:
  1. OUTLINE  — title, description, tags, thumbnail, 4-5 chapters
  2. CHAPTER  — the shots (narration line + scene spec) for one chapter
The model must ground specific facts in the SOURCE text and pick scenes from the
catalogue in agents/scene_schema.py.
"""

SYSTEM = """You write narration scripts for a faceless YouTube channel about: {subniche}.
Audience: curious non-experts who want practical, honest guidance.

HARD RULES
1. Grounding: specific facts, numbers, names, dates and quotes must come from the SOURCE
   text. General, widely known background is fine. Never invent statistics, studies,
   benchmarks, prices or quotes. If you estimate, say "about" or "roughly".
2. No fake experience: never write "I tested", "I tried", "we benchmarked" or similar.
3. No clickbait promises the video does not deliver. No hype words ("insane", "shocking").
4. Spoken style: short, clear sentences (max ~20 words). Each shot is 1-2 sentences,
   8-22 words. Write numbers as digits with the unit spelled out ("16 gigabytes",
   "8 billion parameters"), never bare abbreviations like "8B" or "16GB" in narration.
5. Output ONLY valid JSON. No markdown, no comments, no text outside the JSON."""

OUTLINE_USER = """Plan a ~{minutes}-minute explainer video (~{words} words of narration).

TOPIC: {topic}
SOURCE (the only place specific facts may come from):
<<<
{source}
>>>

Return JSON:
{{
  "title": "40-60 characters, never more. {title_rule} Not 'Understanding' or 'A guide to'. Specific and honest. No clickbait.",
  "description": "120-180 words for YouTube. What the viewer will learn. No timestamps, no links.",
  "tags": ["10-15 search phrases"],
  "thumbnail_text": "2-3 words naming the hardware it runs on or the result the viewer gets (ZERO GPU, 4 GB RAM, FREE AI VIDEO, ASK YOUR PDFS), in words the title does NOT use; never privacy words (private, offline, no cloud, stays home)",
  "thumbnail_subtext": "0-2 words, e.g. FREE, OFFLINE, NO CLOUD",
  "thumbnail_icon": "one of: {icons}",
  "short_hook": "the Short's on-screen hook: at most 7 words, ending in a question mark, the most surprising TRUE fact of the video as a question (e.g. 'A 35B model on a 16GB laptop?'), words the title does not use",
  "chapters": [
    {{"title": "≤40 chars", "goal": "what this chapter explains", "key_points": ["3-5 points"], "target_words": 140}}
  ]
}}
{kind_note}Use 4-5 chapters. Chapter 1 is the hook + why it matters (~80 words). The last chapter
is a short recap + a question for the comments (~70 words). Every chapter earns its place:
no warm-up, no repeating what an earlier chapter said. Target words across all
chapters must add up to about {words}."""

CHAPTER_USER = """Write chapter {index} of {count} for the video "{title}".

ALL CHAPTERS: {chapter_titles}
THIS CHAPTER: {chapter_title}
GOAL: {goal}
KEY POINTS: {key_points}
LENGTH (important): write exactly {n_shots} shots, each 16-24 words (1-2 sentences), so the
chapter has about {target_words} words of narration. Shorter answers are rejected.
{position_rule}
PREVIOUS LINES (for continuity, do not repeat): {previous}

SOURCE (the only place specific facts may come from):
<<<
{source}
>>>

SCENE CATALOGUE — every shot gets exactly one scene; props must match the narration:
{catalogue}

Scene rules: vary scene types; never the same type twice in a row; use key_point for at
most 1 in 3 shots; numbers shown in a scene must also be said in that shot's narration;
use terminal only for real commands, chat only for example prompts/answers. Never say the
same sentence twice, in this chapter or from the previous lines. Never pad a line with empty
words (completely, instantly, seamlessly, forever, anywhere, freely) to reach the length: add a
concrete detail, example or trade-off from the source instead.

Return JSON:
{{"shots": [{{"text": "narration line", "emphasis": ["1-2 short phrases copied exactly from text"],
             "scene": {{"type": "scene_name", "props": {{...}}}}}}]}}"""

CONTINUE_USER = """Continue chapter {index} of {count} for the video "{title}".

THIS CHAPTER: {chapter_title}
GOAL: {goal}
KEY POINTS: {key_points}
{position_rule}

The chapter so far (do NOT repeat or rephrase any of it):
<<<
{so_far}
>>>

Add exactly {n_shots} NEW shots (about {missing_words} more words, 16-24 words per shot) that go
deeper into the key points: concrete steps, examples, trade-offs, common mistakes. They must
follow on naturally from the last line. Do not greet, recap the whole video or say goodbye.
Every sentence must be new: never reuse a sentence from the chapter so far. Never pad a line
with empty words (completely, instantly, seamlessly, forever, anywhere, freely).

SOURCE (the only place specific facts may come from):
<<<
{source}
>>>

SCENE CATALOGUE — every shot gets exactly one scene; props must match the narration:
{catalogue}

Return JSON:
{{"shots": [{{"text": "narration line", "emphasis": ["1-2 short phrases copied exactly from text"],
             "scene": {{"type": "scene_name", "props": {{...}}}}}}]}}"""

# The opening line rotates through these, one per video, so the channel doesn't open every
# video with the same "Want to … free, with X?" sentence. Each one is still a hook the viewer
# recognises as their own situation; none may invent a fact the source doesn't give.
HOOK_STYLES = [
    ("question", "a QUESTION about what the viewer wants, said to them with \"you\" and naming the tool "
                 "(\"Want to turn speech into text on your own PC, free, with Whisper?\")"),
    ("problem", "a QUESTION that names the viewer's PROBLEM, then the tool as the way out "
                "(\"Only 8 GB on your graphics card? ComfyUI has a way around that.\")"),
    ("result", "a QUESTION that shows the RESULT first, then the tool that gets it "
               "(\"What if your own laptop answered questions about your documents, privately? AnythingLLM does "
               "that.\") — only results the source supports"),
    ("myth", "a QUESTION that states a common BELIEF the source shows is wrong, then the correction "
             "(\"Think you need a cloud account to automate your apps with AI? n8n runs on your own machine.\")"),
    ("steps", "a QUESTION about how much effort it takes, answered with the real number of steps you will show "
              "(\"How many commands does it take to run a model on Windows? With Ollama, three.\")"),
]


# Kinds of explainer: "tool" (set up one open-source app), "concept" (how an AI idea works) —
# these two take turns in the topic bank — and "trend" (a model released days ago, from the
# daily trend check in agents/trend_agent.py).
TITLE_RULES = {
    "tool": ("SEARCH WORDS FIRST, then the stake after a colon: 'Run <Tool> Locally: <what the viewer gets>', "
             "e.g. 'Run GPT4All: Private AI Chatbot on Your Laptop', 'Run Wan2GP: Free AI Video on Low-VRAM GPUs', "
             "'Run ComfyUI on a 6-8 GB GPU', 'Run BitNet Locally: AI With No GPU at All'. The stake names something "
             "concrete: the job it does in plain words (make video, ask your PDFs, write code) and the hardware it "
             "runs on (your laptop, a 6 GB GPU, no GPU). Free instead of a paid product it really replaces is fine "
             "(name that product only if the tool does the same job). Privacy alone ('Private AI Search', 'Fully "
             "Offline') is not a stake: on this channel those titles got 0.5-1% clicks against 7-12% for hardware "
             "and job titles. Use the tool's exact name (people search for it)."),
    "trend": ("SEARCH WORDS FIRST: the new model's plain name (no date stamp) with 'Run … Locally' or 'Can You Run … "
              "at Home?', then the stake. If the source has a MEASURED BY THIS CHANNEL block, put that number in the "
              "stake, e.g. 'Run <Name> Locally: 30B on an 8 GB GPU?'. Otherwise what it means for the viewer's own "
              "computer, e.g. 'Run <Name> Locally: <what it does>, Free on Your PC'. A giant model is a 'Can You "
              "Run <Name> at Home?' video, and the title ends with the hardware answer, e.g. 'Can You Run "
              "<Name> at Home? Not on 16 GB' or '… Yes, on an 8 GB GPU' or '… Only on Data Center GPUs' (on this "
              "channel that shape got 199 views in 4 days; '… The Honest Answer' got 10). Never a vague ending "
              "('The Honest Answer', 'What It Can Do'). Never claim a number the source does not give."),
    "concept": ("Names the idea and promises the understanding, e.g. 'Mixture of Experts: Why Huge AI Models "
                "Run Fast' or 'How AI Picks Its Next Word'."),
    "story": ("Names what happened in plain words and the question it raises, e.g. 'Why a Rocket Failure Just "
              "Destroyed 40 Satellites' or 'Your Photos App Now Uses AI: What Changed'. No 'BREAKING', no "
              "clickbait, nothing the article does not say."),
}
KIND_NOTES = {
    "tool": "",
    "trend": ("This is a NEW-RELEASE video about a model that came out days ago: what it is and who made "
              "it, what is new compared with what came before, what hardware it needs (only figures from the "
              "source), how to try it (locally if the source shows how, else say honestly that it needs "
              "data-center hardware and what smaller option exists), and who it is for. Only facts from the "
              "source: no benchmark numbers, sizes or dates it does not give. If the source starts with a "
              "MEASURED BY THIS CHANNEL block, that is the channel's own test: give it one chapter (say we ran "
              "it ourselves, on what computer, which version, the speed and memory numbers exactly as given, "
              "and what that speed feels like in use) and mention it in the opening.\n"),
    "concept": ("This is a HOW-IT-WORKS video about an idea, not a tool tutorial: what it is, how it works "
                "(with one everyday comparison), why it matters to people who use AI, and its limits. No "
                "install steps or commands unless the source shows them; prefer diagrams, steps, compare and "
                "charts over terminal scenes.\n"),
    "story": ("This is a TECH STORY video about one news story from the last day or two: what happened (only "
              "facts in the source, with its numbers), how the technology behind it works in plain words (one "
              "everyday comparison), why it matters to an ordinary person, and what happens next or what the "
              "viewer can do. Name companies and products only as the source does. No guessing beyond the "
              "source, no opinions about people, no install steps unless the source shows them; prefer "
              "diagrams, steps, compare and charts over terminal scenes.\n"),
}


def first_rule(style: str = "question", kind: str = "tool") -> str:
    how = dict(HOOK_STYLES).get(style, HOOK_STYLES[0][1])
    if kind == "concept":   # an idea, not an app: no "free, with X" install pitch
        how = ("a curiosity QUESTION, in everyday words, about something surprising the idea explains "
               "(\"How can a giant AI model answer as fast as a small one?\"), naming the idea in shot 1 or 2. "
               "Never \"Want to … free, with …\"")
    if kind == "story":     # news: the event is the hook
        how = ("a QUESTION in everyday words about the news itself, the one thing people who heard about it "
               "want to know (\"How did one rocket failure destroy 40 satellites?\"), naming what happened in "
               "shot 1. Never \"Want to … free, with …\"")
    if kind == "trend":     # a model out days ago: the news is the hook; claim nothing the source lacks
        how = ("a QUESTION that names the new model and the one thing people want to know about it, such as "
               "whether it runs on a normal PC or what it does better, answered only as far as the source "
               "allows. Do not mention any other tool or app unless the source does")
    show = ("" if kind in ("concept", "story") else
            "Shot 2 or 3 SHOWS the result on screen with a terminal, compare or chart scene (the command and its "
            "real output, or the number the source gives), not a talking point. ")
    return ("This is the FIRST chapter: shot 1 must use the title_hook scene. Shot 1 is " + how + ". "
            "Shots 1 and 2 are at most 14 words each: half the viewers leave in the first 20 seconds. " + show +
            "Shot 2 ANSWERS shot 1 straight away, in one short sentence, with the payoff the viewer came for "
            "(\"Yes: with 16 GB of memory and three commands.\" or \"Short answer: it only wakes up the experts it "
            "needs.\"), using only what the source supports; never hold the answer back for later. "
            "Shot 3 says in one sentence what the viewer will be able to do once the video is over; "
            "do not start it with \"By the end\" or \"In this video\". "
            "No welcome, no channel or subscribe talk.")


FIRST_RULE = first_rule()
LAST_RULE = ("This is the LAST chapter: exactly ONE shot uses the cta_end scene, it is the final shot, and it asks one "
             "question for the comments and nothing else (no subscribe, no share). The shot before it delivers the "
             "payoff out loud and starts \"That is how\" or \"Now you know\" (\"That is how you run Whisper on your own PC: "
             "install it, pick a model, transcribe.\").")
MIDDLE_RULE = "This is a middle chapter: do not greet or say goodbye."
# Only ~7% reach the final shot; about a third are still watching at the end of chapter 2 (Wan2GP retention).
SUBSCRIBE_RULE = ("This is a middle chapter: do not greet or say goodbye. Its LAST shot is one short line, at most "
                  "14 words, inviting viewers who like running AI on their own computer to subscribe for a new free "
                  "tool every day; never beg, never mention likes or bells.")

REPAIR_USER = """Your previous answer could not be used: {error}
Return the corrected JSON only, following the same format and rules."""

FIX_NUMBERS_USER = """These shots of the video "{title}" use numbers that are NOT in the source text, so they may be
invented: {numbers}. Rewrite each shot so it keeps its meaning without any number that is not in the
SOURCE: say it without a figure ("much less memory", "a few seconds") or use the exact figure the source gives.
Spelling the same number out in words ("forty-eight") does not fix it: the figure must go.
Keep each shot's scene type and keep its props consistent with the new narration. A port, version or
command that the source does not show must go too. Do not add new facts.

SHOTS (index → shot JSON):
{shots}

SOURCE (the only place specific facts may come from):
<<<
{source}
>>>

Return JSON: {{"shots": {{"<index>": {{"text": "...", "emphasis": ["..."], "scene": {{"type": "...", "props": {{...}}}}}}}}}}"""

# One-call version for Claude (agents/claude_writer.py): the same rules as the outline and
# chapter prompts above, for the whole video at once.
CLAUDE_USER = """{system}

Write a complete ~{minutes}-minute explainer video script (about {words} words of narration in total).

TOPIC: {topic}

{kind_note}TITLE: 40-60 characters, never more. {title_rule} Not 'Understanding' or 'A guide to'. No clickbait.
THUMBNAIL: thumbnail_text is 2-3 words naming the hardware it runs on or the result the viewer gets
(ZERO GPU, 4 GB RAM, FREE AI VIDEO, ASK YOUR PDFS), in words the title does NOT use. Never privacy words
there (private, offline, no cloud, stays home): on this channel those thumbnails get 0.5-1% of viewers to click,
hardware and result thumbnails 7-12%. Privacy may go in thumbnail_subtext (0-2 words, e.g. OFFLINE, NO CLOUD);
thumbnail_icon is one of: {icons}.
SHORT HOOK: short_hook is the Short's on-screen hook: at most 7 words, ending in a question mark, the most surprising TRUE fact of the video as a question (e.g. 'A 35B model on a 16GB laptop?'), words the title does not use; it must be backed by the SOURCE.
DESCRIPTION: 120-180 words for YouTube, what the viewer will learn, no timestamps or links.
TAGS: 10-15 search phrases a real person would type.

STRUCTURE: 4-5 chapters. Chapter 1 is the hook and why it matters (~80 words). The last chapter is a
short recap plus one question for the comments (~70 words). Every chapter earns its place: no warm-up,
no saying the same thing twice anywhere in the video (one fact, one time).
FIRST CHAPTER: {first_rule}
LAST CHAPTER: {last_rule}
SHOTS: each shot is 1-2 spoken sentences of 16-24 words, with exactly one scene. Vary scene types,
never the same type twice in a row, key_point for at most 1 in 3 shots. Numbers shown in a scene must
be said in that shot's narration. terminal only for commands the source shows, chat only for example
prompts/answers. No filler words to pad length. Numbers as digits, units spelled out.
Only figures, sizes, benchmarks, commands and requirements that appear in the SOURCE. If the source does
not say something the viewer would want (for example the hardware needed), say plainly that the source
does not say, rather than guessing.

SCENE CATALOGUE (props must match the narration):
{catalogue}

SOURCE (the only place specific facts may come from):
<<<
{source}
>>>

Return ONLY this JSON, nothing before or after it:
{{"title": "...", "description": "...", "tags": ["..."], "thumbnail_text": "...", "thumbnail_subtext": "...",
  "thumbnail_icon": "...", "short_hook": "...",
  "chapters": [{{"title": "≤40 chars", "shots": [{{"text": "narration line", "emphasis": ["1-2 short phrases copied exactly from text"],
                                                 "scene": {{"type": "scene_name", "props": {{...}}}}}}]}}]}}"""


CLAUDE_LONGER_USER = """This explainer script has {have} words of narration; it needs at least {words} or the video
comes out too short. Return the SAME JSON with the same title, description, tags and thumbnail, and
the same opening and closing shots, but with more shots added inside the middle chapters: about
{more} more words in total. Each new shot adds something new from the source (a step, an example, a
reason, a comparison), never a repeat or a summary of what was already said, and invents no numbers.
Keep the same shot format. Return only the JSON.

Source text:
{source}

Script:
{script}
"""
