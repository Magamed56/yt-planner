"""Английские главы «Чемодана» из русских: те же якоря, кадры и звуки, свой текст → chapters/<глава>-en.json.
python3 -I long/01-suitcase/build/en_chapters.py   (заодно числа в words/*-en-*.json — словами, как в сценарии)"""
import json
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
S2 = {"pan": 0.32, "gain": -1}
M, F = "main", "second"
# строка: (кто, пауза перед репликой, текст)
T = {
 "hotel": [
  (M, None, "{@trouble}*One problem*: | the flight isn’t for | another *five hours*. | {@where}So where does | the *suitcase* go? | Not on the floor — | there are {@many}*thousands* of them. | {@then}So… | {@up}up the *lift*, | {+0.3}{@shelf}onto a *shelf*, | {+1.3}{@night}*lights out*. | {+0.3}{@this}It’s a *hotel* | for *suitcases!* | {@robots}*Robot cranes* | tuck each one | into its *own spot* | and *remember* who’s where. | In *Singapore*, | one terminal alone | has room for | {@number}*twenty-four* | *hundred*.{@counted}"),
  (F, None, "{@duck}Did my *duck* get | a room *with a view?*"),
  (M, 0.45, "{@gave}Sure. | {@view}A view | of *another suitcase*. | {@nobody}But *nobody* sleeps | through their flight: | when it’s time, | {@wakes}the *crane* comes | with a *wake-up call*.")],
 "tag": [
  (M, None, "Now for | {@bad}some *trouble*. | {@tagword}The tag {@crumple}got *crumpled*. | {+0.35}{@lasers}The *lasers* try, | {@shine}and try… | {+0.15}{@nothing}and *nothing*. | {@noname}A suitcase *with no name!* | {@such}That’s {@two}*two or three* | in every *hundred*. | {@where}So where do they go? | {@human}To a *human!* | {+0.9}{@he}He {@fix}*smooths out* the tag | {@types}and types {@number}the *number* | in himself. | {+0.25}{@minutes}A couple of *minutes* — | {@back}and it’s *back* | on the road. | {+0.2}{@around}{@l2}*Lasers*, | {@robots}*robots*, | {@ct}*CT scanners* everywhere… | {@hero}and the *hero* | is a guy | {@keyb}*with a keyboard*."),
  (F, 0.45, "{@old}What about *old* tags? | {@collect}I *collect* them!"),
  (M, 0.35, "{@off}*Take them off!* | {@oldtag}An old tag | {@ticket}is an *old ticket*. | {@scanner}The scanner might | {@reads}read *that one* — | {@leaves}and your suitcase goes | {@vac}on *last year’s vacation*. | {+0.45}{@without}*Without you*.")],
 "plane": [
  (M, None, "{@ready}The flight’s *ready*. | {@cart}A *cart*, | {@air}some fresh air — | {@jet}and the *plane!* | {@big}On *big* jets, | bags go in | {@cont}by the *container*: | {@packed}packed early, | {@closed}*closed up*, | {+0.9}{@pushed}*rolled in*. | {+0.7}{@small}*Small* planes do it | the honest way. | {@loader}A *loader* | climbs inside | {@stacks}and stacks the suitcases | {@hands}*by hand*. | {@one}Side {@other}by side. | {+0.1}{@tight}*Tight*. | {+0.1}{@level}*Level*. | {+0.15}{@tetris}It’s {@game}*Tetris!* | {+0.35}{@only}Just {@heavy}*heavier*."),
  (F, 0.6, "{@there}*There it is!* | {@ours}Ours! | {@waves}It’s *waving* at me!"),
  (M, 0.6, "{@dont}Suitcases *don’t wave*. | {+0.3}{@was}That was the *tag*.")],
 "transfer": [
  (M, None, "And now — | {@most}the most *dangerous* | place of all. | {@belt}Not the belt. | {@jet}Not the plane. | {+0.2}{@transfer}*The layover!* | {+0.3}{@you}You’ve got | {@you40}*forty minutes* — | {@him}and so does | {@him40}*your suitcase*. | {@yourun}*You* run. | {@hruns}*It* runs, too: | {@offjet}off the plane, | {@onbelt}onto the belt, | {@laser}under the *laser*, | {@fast}and off | {@newjet}to the *next plane*. | {+0.3}{@late}Some | *don’t make it*. | {+0.5}{@almost}Nearly | {@four}*four* in *ten* | baggage mishaps | {@happen}happen | {@here}*right here*."),
  (F, 0.6, "{@phew}Phew… | {@made}We *made it!* | {@whatof}Did the *suitcase?*"),
  (M, 0.7, "{@this}Well… | {@soon}we’re about | {@know}to *find out*.")],
 "lost": [
  (M, None, "{@belt}The carousel *turns*. | {+0.3}{@none}*No sign* of ours. | {+0.55}{@panic}*Panic?* | {+0.2}{@calm}Easy — | {@letscount}let’s do the *math!* | {+0.2}{@thousand}For every *thousand* | passengers, | there are about {@five}*five* | baggage mishaps. | {+0.3}{@three}*Three* out of {@four}*four* | are just {@late}*delays*: | the suitcase | {@arrive}shows up *later*. | {+0.2}{@forever}The ones gone | *for good?* | About {@one}*one…* | in {@of5000}*five thousand* | passengers. | {+0.3}{@search}Still, | we have to *look*. | {@desk}So, to the *desk*. | {@base}There’s a shared *database* | used by {@more}more than | {@n500}*five hundred* | companies | around the {@world}*world*. | {+0.3}{@question}And one *simple* question: | {@which}what does your *suitcase* | look like?"),
  (F, None, "{@black}It’s *black!* | {@wheels}It has *wheels!*"),
  (M, 0.5, "{@congrats}Congratulations. | {+0.15}{@half}So does | *half this room*. | {+0.3}{@ours}*Ours* is | {@yellow}*yellow*, | {@two}with *two* | {@stickers}stickers. | {+0.15}{@duck}And a *duck!* | {+0.25}{@remember}So remember | {@things}*two things*. | {+0.1}{@photo}*Take a photo* | of your suitcase | {@before}before you fly. | {+0.15}{@note}And put a *note* | with your {@phone}*phone number* | inside. | {+0.3}{@tag}The tag outside | can {@tear}*tear off* — | {@stays}the *note* | {@rest}stays.")],
 "store": [
  (M, None, "{@owner}And what if they | {@found}*never* find the *owner?* | {+0.25}{@america}In the *U.S.*, | they search for up to | {@months}*three months*. | {+0.15}{@pay}Then they {@pays}*pay* you | for the loss. | {+0.15}{@leave}And the suitcase *goes…* | {+0.3}{@shop}*to a store!* | {+0.15}{@alabama}It’s in *Alabama*, | {@buys}and it buys | lost luggage | {@blind}*without looking* inside. | {+0.15}{@weight}*By the pound!* | {+0.35}{@once}One time, they found | {@watch}a platinum *watch*. | {+0.1}{@price}It was appraised | at {@sixty}*sixty-four* | *thousand* dollars.{@priced}"),
  (F, 0.45, "{@ducks}Do they have *ducks?*"),
  (M, 0.45, "{@check}We’ll *find out…* | {+0.6}{@when}when we lose | {@you}*you*.")],
 "final": [
  (M, None, "{@stop}*Wait*. | {+0.35}{@quiet}Shh. | {+0.4}{@belt}The belt just *jerked*. | {+0.25}{@flaps}The flaps… | {+0.35}{@clap}*whap!* | {+0.3}{@yellow}*Yellow!* | {@two}Two *stickers!* | {@ours}*It’s ours!*"),
  (F, None, "{@open}*Open it!* | {@quick}Hurry! | {+0.35}{@hooray}Yay, | she’s *okay!*"),
  (M, 0.5, "{@wait}Hold on. | {+0.35}{@laser}*Lasers*, | {@ct}a *CT scanner*, | {@hotel}a *hotel*, | {@planes}*two* {@plane2}*planes…* | {+0.3}{@all}*All of that* — | so {@yours}your *duck* | could go | {@vacation}on *vacation?*"),
  (F, 0.5, "{@tired}She’s *tired*. | {@onemore}She needs | *another one*."),
  (M, 0.5, "{@good}Fine. | {+0.3}{@but}But she brings | {@own}her *own* suitcase.{@said}")],
 "frag": [
  (M, None, "{@put}You put your *suitcase* | on the belt. | {@theflaps}The flaps go — | {@whap}*whap!* | {@gone}And it’s *gone*. | {@whereto}*Where to?* | {@behind}Behind that *wall*, | it takes a *ride* | of its own. | {@london}At London *Heathrow*, | Terminal *Five* alone | has {@eleven}*eleven miles* | of *belts!* | {@first}First stop — | a gate full of *lasers*. | {@hunt}They hunt for the *tag* | from every side: | {@digits}*ten* digits, | that’s its {@ticket}*ticket*. | {@next}And next — | a *CT scanner*, | just like in a hospital. | {@sees}It sees *everything*. | {@yep}Yep. | The {@theduck}*duck*, too."),
  (F, None, "{@hey}*Hey!* | {@my}That’s *my* duck!"),
  (M, None, "{@here}And here’s | the *junction*. | {@system}The system already | knows the *flight*. | {@pusher}The pusher goes — | {@bam}*bam!* | {@slides}and the suitcase | slides onto | its *own line*.")]}
MARKS = {"transfer": {"offbelt": "laser-0.35", "ten": "four+1.2"}}
# начало ролика: по-русски собрано вручную (build/fragment-ru.json), по-английски — обычной главой
FRAG = {
 "lead": 0.3, "tail": 1.5,
 "timelines": {"../scene/timeline-en.json": {"flaps": "whap", "pov": "behind-0.18", "portal": "first-0.15", "digits_from": "digits-0.36", "digits_to": "ticket", "ok": "ticket+0.2", "ct": "next-0.12",
                                            "duck": "theduck", "junction": "here-0.16", "push": "bam", "end": "END"}},
 "shots": [{"at": 0, "still": "../frames/s01-checkin.png", "keys": [[0, 960, 540, 1.0], [1, 1010, 470, 1.32]]}, {"at": "whap-0.28", "clip": "../render/frag-en-3d.mp4"},
           {"at": "gone+0.75", "still": "../frames/s02-gone.png", "keys": [[0, 1480, 400, 1.55], [0.3, 1480, 400, 1.55], [0.85, 900, 470, 1.28], [1, 890, 470, 1.3]]}, {"at": "behind-0.18", "clip": "../render/frag-en-3d.mp4"}],
 "sfx": [("hall", 0, "behind-0.08", -14, [.3, .5]), ("belt", 0, "behind-0.08", -20, [.3, .4]), ("flaps", "whap+0.04", None, -7), ("whoosh", "behind-0.38", None, -12), ("belt", "behind-0.28", "first", -12, [.3, .4]),
         ("whoosh", "behind+1.68", None, -17, None, -.5), ("whoosh", "behind+3.06", None, -17, None, .5), ("whoosh", "behind+4.86", None, -17, None, -.5), ("whoosh", "first-0.84", None, -15, None, .4),
         ("belt", "first-0.2", "next", -18, [.3, .4]), ("laser", "first+0.2", None, -21), ("beeps", "digits-0.36", None, -22, None, .2), ("ct", "next-0.22", None, -17), ("duck", "hey+0.1", None, -10, None, .15),
         ("whoosh", "here-0.31", None, -13), ("belt", "here-0.26", "bam+1.94", -15, [.3, 1.2]), ("pusher", "here+1.1", None, -15, None, -.4), ("pusher", "here+2.5", None, -15, None, .45), ("pusher", "bam-0.06", None, -7),
         ("hall", "bam+0.74", "END", -13, [1.2, .5])]}
NUM = {"11": [("eleven", 0)], "5": [("five", 0)], "10": [("ten", 0)], "40": [("forty", 0)], "500": [("five", 0), ("hundred", .2)], "5000": [("five", 0), ("thousand", .27)], "2400": [("twenty-four", 0), ("hundred", .7)],
       "$64000": [("sixty-four", 0), ("thousand", .62), ("dollars", 1.05)]}


def main():
    for p in sorted((EP / "words").glob("suitcase-*-en-*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        d[0]["words"] = [[round(t + k, 3), x] for t, w in d[0]["words"] for x, k in NUM.get(w.replace(",", "").rstrip("."), [(w, 0)])]
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    for ch, lines in T.items():
        if ch == "frag":
            C = {"id": ch, "lang": "en", "voice": {}, "words": {}, **FRAG, "out": "../out/chapters/frag-en.mp4"}
            C["sfx"] = []
            for n, at, to, gain, *rest in FRAG["sfx"]:
                x = {"file": f"../audio/sfx/{n}.wav", "at": at, "gain": gain}
                if to is not None:
                    x.update(to=to, loop=True)
                if n in ("hall", "belt", "laser", "ct"):
                    x["duck"] = True
                if rest and rest[0]:
                    x["fade"] = rest[0]
                if len(rest) > 1:
                    x["pan"] = rest[1]
                C["sfx"].append(x)
        else:
            raw = (EP / f"chapters/{ch}-ru.json").read_text(encoding="utf-8")
            ru = json.loads(raw)
            C = json.loads(raw.replace("-ru-", "-en-").replace("-ru.", "-en.").replace("/sfx/tag_", "/sfx/en/tag_").replace("/sfx/plane_", "/sfx/en/plane_").replace("/sfx/transfer_", "/sfx/en/transfer_"))
            C["lang"] = "en"
            have = {a for _, _, t in lines for a in __import__("re").findall(r"\{@(\w+)\}", t)} | set(MARKS.get(ch, {}))
            need = {a for x in ru["lines"] for a in __import__("re").findall(r"\{@(\w+)\}", x["text"])}
            if need - have:
                raise SystemExit(f"{ch}: нет якорей {need - have}")
            if ch in MARKS:
                C["marks"] = MARKS[ch]
        C["voice"] = {w: f"../audio/voice/suitcase-{ch}-en-{w}.wav" for w in (M, F)}
        C["words"] = {w: f"../words/suitcase-{ch}-en-{w}.json" for w in (M, F)}
        C["lines"] = [{"speaker": who, **({"gap": gap} if gap else {}), **(S2 if who == F else {}), "text": text} for who, gap, text in lines]
        if ch == "store":                                          # тихое последнее «you»: гул и свист под ним убраны, фраза чуть громче
            C["lines"][-1]["gain"] = 3
            for x in C["sfx"]:
                if x["file"].endswith("store_room.wav"):
                    x.update(to="when+0.06", fade=[0.3, 0.35])
                elif x["at"] == "you-0.1":
                    x["gain"] = -27
        (EP / f"chapters/{ch}-en.json").write_text(json.dumps(C, ensure_ascii=False, indent=1), encoding="utf-8")
    print("главы:", ", ".join(T))


main()
