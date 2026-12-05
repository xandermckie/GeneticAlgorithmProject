# solo Seminar Learning Association scheduler.
# each activity gets a room, a time, and a facilitator. we breed a population of random schedules.
# standard library random is enough here. population is 250, not millions.

import math
import random
import sys
from pathlib import Path

ACTS = [
    "SLA101A",
    "SLA101B",
    "SLA191A",
    "SLA191B",
    "SLA201",
    "SLA291",
    "SLA303",
    "SLA304",
    "SLA394",
    "SLA449",
    "SLA451",
]

# enrollment, preferred, other. preferred is for points only, never for picking a facilitator.
# zeldin is on both lists for 449. he counts as preferred, so he is not in other.
INFO = {
    "SLA101A": (40, {"Glen", "Lock", "Banks"}, {"Numen", "Richards", "Shaw", "Singer"}),
    "SLA101B": (35, {"Glen", "Lock", "Banks"}, {"Numen", "Richards", "Shaw", "Singer"}),
    "SLA191A": (45, {"Glen", "Lock", "Banks"}, {"Numen", "Richards", "Shaw", "Singer"}),
    "SLA191B": (40, {"Glen", "Lock", "Banks"}, {"Numen", "Richards", "Shaw", "Singer"}),
    "SLA201": (60, {"Glen", "Banks", "Zeldin", "Lock", "Singer"}, {"Richards", "Uther", "Shaw"}),
    "SLA291": (50, {"Glen", "Banks", "Zeldin", "Lock", "Singer"}, {"Richards", "Uther", "Shaw"}),
    "SLA303": (25, {"Glen", "Zeldin"}, {"Banks"}),
    "SLA304": (20, {"Singer", "Uther"}, {"Richards"}),
    "SLA394": (15, {"Tyler", "Singer"}, {"Richards", "Zeldin"}),
    "SLA449": (30, {"Tyler", "Zeldin", "Uther"}, {"Shaw"}),
    "SLA451": (90, {"Lock", "Banks", "Zeldin"}, {"Tyler", "Singer", "Shaw", "Glen"}),
}

# handout says 7 rooms up top. the table has 9. using the table.
ROOMS = {
    "Beach 201": 18,
    "Beach 301": 25,
    "Frank 119": 95,
    "Loft 206": 55,
    "Loft 310": 48,
    "James 325": 110,
    "Roman 201": 40,
    "Roman 216": 80,
    "Slater 003": 32,
}
ROOM_NAMES = list(ROOMS)
TIMES = ["10 AM", "11 AM", "12 PM", "1 PM", "2 PM", "3 PM"]
HOURS = {"10 AM": 10, "11 AM": 11, "12 PM": 12, "1 PM": 13, "2 PM": 14, "3 PM": 15}
FACS = [
    "Lock",
    "Glen",
    "Banks",
    "Richards",
    "Shaw",
    "Singer",
    "Uther",
    "Tyler",
    "Numen",
    "Zeldin",
]

POP = 250
MIN_GENS = 100
MAX_GENS = 400
MUT_START = 0.01
STALL_NEED = 5  # flat generations in a row before mutation gets cut
MAX_HALVES = 4

# gene is (room, time, facilitator), same order as the activities every time.


def hour_gap(t1, t2):
    return abs(HOURS[t1] - HOURS[t2])


def is_roman_or_beach(rm):
    return rm.startswith("Roman") or rm.startswith("Beach")


def fac_match(act, fac):
    # points for who got the activity. lists are not used when we pick.
    _enr, pref, other = INFO[act]
    if fac in pref:
        return 0.5
    if fac in other:
        return 0.2
    return -0.1


def room_pts(cap, enr):
    # buckets are exclusive. over 3 times does not also take the 1.5 times penalty.
    if cap < enr:
        return -0.5
    if cap > 3 * enr:
        return -0.4
    if cap > 1.5 * enr:
        return -0.2
    return 0.3


def section_gap_pts(t1, t2):
    # the two sections of SLA 101, or the two of SLA 191.
    # more than 4 hours is only 10 AM and 3 PM.
    gap = hour_gap(t1, t2)
    if gap > 4:
        return 0.5
    if gap == 0:
        return -0.5
    return 0.0


def cross_pts(t1, rm1, t2, rm2):
    # one SLA 191 section and one SLA 101 section.
    gap = hour_gap(t1, t2)
    if gap == 1:
        add = 0.5
        # back to back, and the walk is Roman or Beach versus somewhere else.
        if is_roman_or_beach(rm1) != is_roman_or_beach(rm2):
            add -= 0.4
        return add
    if gap == 2:
        return 0.25
    if gap == 0:
        return -0.25
    return 0.0


def activity_pts(sched, i, fac_counts, slot_counts, room_slots):
    # one activity. starts at 0, then the per activity rules.
    rm, tm, fac = sched[i]
    act = ACTS[i]
    enr = INFO[act][0]
    score = 0.0

    # somebody else already has this room at this time. once, not per extra activity.
    if room_slots[(rm, tm)] > 1:
        score -= 0.5

    score += room_pts(ROOMS[rm], enr)
    score += fac_match(act, fac)

    # facilitator alone this hour, or stacked on top of another activity.
    if slot_counts[(fac, tm)] == 1:
        score += 0.2
    else:
        score -= 0.2

    # how many activities this facilitator has all day.
    n = fac_counts[fac]
    if n > 4:
        score -= 0.5
    elif n < 3 and not (fac == "Tyler" and n < 2):
        # under 3. tyler skips this only when he has under 2. at 2 he still eats it.
        score -= 0.4

    return score


def pair_pts(sched):
    # pair rules get added once. not pasted onto both activities.
    add = 0.0
    by_act = {ACTS[i]: sched[i] for i in range(len(ACTS))}

    def rm_time(name):
        rm, tm, _fac = by_act[name]
        return rm, tm

    sec_101 = (rm_time("SLA101A"), rm_time("SLA101B"))
    sec_191 = (rm_time("SLA191A"), rm_time("SLA191B"))
    add += section_gap_pts(sec_101[0][1], sec_101[1][1])
    add += section_gap_pts(sec_191[0][1], sec_191[1][1])
    for rm191, t191 in sec_191:
        for rm101, t101 in sec_101:
            add += cross_pts(t191, rm191, t101, rm101)

    # same facilitator in back to back hours. gap of 1 only.
    # same slot and the 1 hour gap stay on the normal load rules.
    groups = {}
    for rm, tm, fac in sched:
        groups.setdefault(fac, []).append((tm, rm))
    for slots in groups.values():
        for a in range(len(slots)):
            for b in range(a + 1, len(slots)):
                if hour_gap(slots[a][0], slots[b][0]) != 1:
                    continue
                add += 0.5
                if is_roman_or_beach(slots[a][1]) != is_roman_or_beach(slots[b][1]):
                    add -= 0.4
    return add


def fitness(sched):
    # ponytail: count dictionaries, not a fancy index. 11 activities.
    fac_counts = {}
    slot_counts = {}
    room_slots = {}
    for rm, tm, fac in sched:
        fac_counts[fac] = fac_counts.get(fac, 0) + 1
        slot_counts[(fac, tm)] = slot_counts.get((fac, tm), 0) + 1
        room_slots[(rm, tm)] = room_slots.get((rm, tm), 0) + 1

    total = 0.0
    for i in range(len(ACTS)):
        total += activity_pts(sched, i, fac_counts, slot_counts, room_slots)
    total += pair_pts(sched)
    return total


def softmax(scores):
    # shift by the maximum so the exponential stays finite when scores get large.
    top = max(scores)
    exps = [math.exp(s - top) for s in scores]
    total = sum(exps)
    return [e / total for e in exps]


def rand_sched():
    # any room, any time, any facilitator. preferred list is not a filter.
    return [
        (random.choice(ROOM_NAMES), random.choice(TIMES), random.choice(FACS))
        for _ in ACTS
    ]


def cross(a, b):
    # cut so both parents actually land in each kid.
    cut = random.randrange(1, len(a))
    return a[:cut] + b[cut:], b[:cut] + a[cut:]


def mutate(sched, mut):
    # each room, time, and facilitator rolls on its own. new value comes from that domain.
    kid = []
    for rm, tm, fac in sched:
        if random.random() < mut:
            rm = random.choice(ROOM_NAMES)
        if random.random() < mut:
            tm = random.choice(TIMES)
        if random.random() < mut:
            fac = random.choice(FACS)
        kid.append((rm, tm, fac))
    return kid


def next_pop(pop, scores, mut):
    # parents stay read only. kids go in a fresh list.
    best_i = max(range(len(scores)), key=lambda i: scores[i])
    weights = softmax(scores)
    kids = []
    # 125 pairs, both kids kept. that is 250, then one slot becomes the elite.
    for _ in range(POP // 2):
        parent_a = random.choices(pop, weights=weights, k=1)[0]
        parent_b = random.choices(pop, weights=weights, k=1)[0]
        kid_a, kid_b = cross(parent_a, parent_b)
        kids.append(mutate(kid_a, mut))
        kids.append(mutate(kid_b, mut))
    # best parent copied as-is so the final generation still holds it.
    kids[0] = list(pop[best_i])
    return kids


def schedule_text(sched, score):
    lines = [
        f"best fitness (final generation): {score:.2f}",
        "",
        f"{'time':<5}  {'activity':<8}  {'room':<12}  facilitator",
    ]
    order = sorted(range(len(ACTS)), key=lambda i: (HOURS[sched[i][1]], ACTS[i]))
    for i in order:
        rm, tm, fac = sched[i]
        lines.append(f"{tm:<5}  {ACTS[i]:<8}  {rm:<12}  {fac}")
    return "\n".join(lines) + "\n"


def ascii_chart(history):
    # * best, + average, . worst. no extra libraries.
    bests = [row[0] for row in history]
    avgs = [row[1] for row in history]
    worsts = [row[2] for row in history]
    lo = min(worsts)
    hi = max(bests)
    if hi == lo:
        hi = lo + 1.0
    height = 12
    width = min(len(history), 60)

    def take(series):
        if len(series) <= width:
            return series
        last = len(series) - 1
        idx = [round(i * last / (width - 1)) for i in range(width)]
        return [series[i] for i in idx]

    cols_b = take(bests)
    cols_a = take(avgs)
    cols_w = take(worsts)
    grid = [[" "] * width for _ in range(height)]

    def row_for(value):
        t = (value - lo) / (hi - lo)
        row = height - 1 - int(round(t * (height - 1)))
        if row < 0:
            return 0
        if row >= height:
            return height - 1
        return row

    for x in range(width):
        grid[row_for(cols_w[x])][x] = "."
        grid[row_for(cols_a[x])][x] = "+"
        grid[row_for(cols_b[x])][x] = "*"

    print("fitness over generations")
    print(f"hi {hi:.2f}")
    for row in grid:
        print("  " + "".join(row))
    print(f"lo {lo:.2f}")
    if len(history) <= width:
        print(f"* best   + average   . worst   ({len(history)} generations)")
    else:
        print(f"* best   + average   . worst   ({len(history)} generations, squeezed onto {width} columns)")


def self_check():
    # differences so the shared penalties cancel. one full schedule so a dropped rule shows up.
    def swap(base, name, rm, tm, fac):
        sched = list(base)
        sched[ACTS.index(name)] = (rm, tm, fac)
        return sched

    base = [
        ("Roman 201", "10 AM", "Lock"),
        ("Loft 310", "11 AM", "Banks"),
        ("Loft 206", "12 PM", "Numen"),
        ("Roman 201", "1 PM", "Shaw"),
        ("Roman 216", "2 PM", "Zeldin"),
        ("Loft 206", "3 PM", "Uther"),
        ("Beach 301", "3 PM", "Zeldin"),
        ("Beach 301", "2 PM", "Uther"),
        ("Beach 201", "1 PM", "Numen"),
        ("Slater 003", "12 PM", "Shaw"),
        ("Frank 119", "11 AM", "Lock"),
    ]

    # SLA 304: singer is preferred, richards is other, glen is nobody on that list.
    pref = swap(base, "SLA304", "Beach 301", "2 PM", "Singer")
    other = swap(base, "SLA304", "Beach 301", "2 PM", "Richards")
    rand_fac = swap(base, "SLA304", "Beach 301", "2 PM", "Glen")
    assert math.isclose(fitness(pref) - fitness(other), 0.3, abs_tol=1e-6)
    assert math.isclose(fitness(pref) - fitness(rand_fac), 0.6, abs_tol=1e-6)
    # SLA 449 lists zeldin under both. preferred wins.
    assert fac_match("SLA449", "Zeldin") == 0.5
    assert fac_match("SLA449", "Shaw") == 0.2

    # SLA 303 enrollment 25. beach 301 fits, beach 201 is small, roman 216 is over 3 times.
    # all three rooms are Roman or Beach, so the back to back walk penalty stays off.
    good = swap(base, "SLA303", "Beach 301", "3 PM", "Zeldin")
    small = swap(base, "SLA303", "Beach 201", "3 PM", "Zeldin")
    huge = swap(base, "SLA303", "Roman 216", "3 PM", "Zeldin")
    assert math.isclose(fitness(good) - fitness(small), 0.8, abs_tol=1e-6)
    assert math.isclose(fitness(good) - fitness(huge), 0.7, abs_tol=1e-6)

    # same room same time versus split up. room size stays put, so the gap is the clash.
    together = list(base)
    together[ACTS.index("SLA304")] = ("Beach 301", "2 PM", "Singer")
    together[ACTS.index("SLA394")] = ("Beach 301", "2 PM", "Tyler")
    apart = list(base)
    apart[ACTS.index("SLA304")] = ("Beach 301", "2 PM", "Singer")
    apart[ACTS.index("SLA394")] = ("Beach 301", "10 AM", "Tyler")
    assert math.isclose(fitness(together) - fitness(apart), -1.0, abs_tol=1e-6)

    # tyler with 1 activity skips the under 3 hit. singer with 1 activity does not.
    tyler = swap(base, "SLA394", "Beach 201", "1 PM", "Tyler")
    singer = swap(base, "SLA394", "Beach 201", "1 PM", "Singer")
    assert math.isclose(fitness(tyler) - fitness(singer), 0.4, abs_tol=1e-6)

    # SLA 101 at 10 AM and 3 PM, versus both at 10 AM.
    # Loft rooms only, so the Roman or Beach split stays off.
    far = [
        ("Loft 206", "10 AM", "Lock"),
        ("Loft 310", "3 PM", "Glen"),
        ("Loft 206", "12 PM", "Banks"),
        ("Loft 310", "12 PM", "Numen"),
        ("Roman 216", "2 PM", "Zeldin"),
        ("Frank 119", "1 PM", "Uther"),
        ("Beach 301", "1 PM", "Richards"),
        ("Slater 003", "2 PM", "Shaw"),
        ("Beach 201", "3 PM", "Singer"),
        ("James 325", "11 AM", "Tyler"),
        ("Frank 119", "11 AM", "Zeldin"),
    ]
    same = list(far)
    same[1] = ("Loft 310", "10 AM", "Glen")
    assert math.isclose(fitness(far), 4.0, abs_tol=1e-6)
    assert math.isclose(fitness(same) - fitness(far), -0.5, abs_tol=1e-6)


def run_search():
    # one generation at a time. the command line and the window both read this.
    # ponytail: one mutation rate for the whole population. per activity rates if a gene is stuck.
    pop = [rand_sched() for _ in range(POP)]
    mut = MUT_START
    halves = 0
    stall = 0
    prev_avg = None
    history = []
    gen = 0

    while True:
        gen += 1
        scores = [fitness(sched) for sched in pop]
        best = max(scores)
        worst = min(scores)
        avg = sum(scores) / POP
        if prev_avg is None:
            gain = None
        elif prev_avg == 0:
            # cannot divide by 0. call it flat.
            gain = 0.0
        else:
            gain = (avg - prev_avg) / abs(prev_avg)

        history.append((best, avg, worst))
        if gain is None:
            gain_txt = "n/a"
        else:
            gain_txt = f"{gain * 100:.2f}%"

        # the printed rate is the one that built this generation. the cut applies next.
        shown_mut = mut
        note = ""
        done = False
        if gen >= MIN_GENS and gain is not None and gain < 0.01:
            stall += 1
        elif gen >= MIN_GENS:
            stall = 0

        if gen >= MAX_GENS:
            note = "hit 400 generations. stopping."
            done = True
        elif gen >= MIN_GENS and stall >= STALL_NEED:
            # after 100 generations, a flat streak cuts mutation in half. 4 cuts, then we stop.
            if halves >= MAX_HALVES:
                note = "mutation already cut 4 times and improvement is still under 1%. stopping."
                done = True
            else:
                mut = mut / 2
                halves += 1
                stall = 0
                note = (
                    f"improvement under 1% for {STALL_NEED} generations. "
                    f"mutation cut to {mut:.6f}"
                )

        schedule = None
        if done:
            best_i = max(range(POP), key=lambda i: scores[i])
            schedule = schedule_text(pop[best_i], scores[best_i])

        yield {
            "gen": gen,
            "best": best,
            "average": avg,
            "worst": worst,
            "improvement": gain_txt,
            "mutation": shown_mut,
            "note": note,
            "history": history,
            "schedule": schedule,
        }
        if done:
            return
        prev_avg = avg
        pop = next_pop(pop, scores, mut)


def main():
    self_check()
    print("self check ok")
    history = []
    schedule = ""
    for rec in run_search():
        print(
            f"generation {rec['gen']:>3}  best {rec['best']:7.2f}  average {rec['average']:7.2f}  "
            f"worst {rec['worst']:7.2f}  improvement {rec['improvement']:>8}  "
            f"mutation {rec['mutation']:.6f}"
        )
        if rec["note"]:
            print(rec["note"])
        history = rec["history"]
        if rec["schedule"] is not None:
            schedule = rec["schedule"]
    Path(__file__).with_name("schedule.txt").write_text(schedule, encoding="utf-8")
    print()
    print(schedule, end="")
    print()
    ascii_chart(history)
    print("wrote schedule.txt")


def show():
    # square green on white. plain tk widgets, so nothing rounds and nothing fades.
    import tkinter as tk

    self_check()
    white = "#ffffff"
    green = "#146c36"
    root = tk.Tk()
    root.title("SLA schedule")
    root.configure(bg=white)
    root.geometry("760x680")

    status = tk.StringVar(value="Ready.")
    running = {"on": False}
    last = {"history": []}

    bar = tk.Frame(root, bg=white)
    bar.pack(fill="x", padx=12, pady=12)

    canvas = tk.Canvas(
        root,
        bg=white,
        height=260,
        highlightthickness=1,
        highlightbackground=green,
    )
    schedule_box = tk.Text(
        root,
        bg=white,
        fg=green,
        height=16,
        font=("Consolas", 11),
        relief="solid",
        bd=1,
        highlightthickness=0,
    )

    def paint(history):
        last["history"] = history
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 20:
            width = 720
        if height < 20:
            height = 260
        pad = 16
        rule = "#d9ead3"
        for i in range(5):
            y = pad + i * (height - 2 * pad) / 4
            canvas.create_line(pad, y, width - pad, y, fill=rule)
        if len(history) < 1:
            return
        worsts = [row[2] for row in history]
        lo = min(worsts)
        hi = max(row[0] for row in history)
        if hi == lo:
            hi = lo + 1.0
        count = len(history)

        def point(index, value):
            if count == 1:
                x = pad
            else:
                x = pad + index * (width - 2 * pad) / (count - 1)
            t = (value - lo) / (hi - lo)
            y = (height - pad) - t * (height - 2 * pad)
            return x, y

        def stroke(series, color):
            pts = []
            for index, value in enumerate(series):
                x, y = point(index, value)
                pts.extend((x, y))
            if len(pts) >= 4:
                canvas.create_line(*pts, fill=color, width=2)
            else:
                x, y = pts
                canvas.create_rectangle(x - 2, y - 2, x + 2, y + 2, outline=color, fill=color)

        stroke([row[2] for row in history], "#8fbc8f")
        stroke([row[1] for row in history], "#3d9a56")
        stroke([row[0] for row in history], green)

    def on_resize(event):
        if event.widget is canvas and last["history"]:
            paint(last["history"])

    canvas.bind("<Configure>", on_resize)

    def write_schedule(text):
        Path(__file__).with_name("schedule.txt").write_text(text, encoding="utf-8")
        schedule_box.configure(state="normal")
        schedule_box.delete("1.0", "end")
        schedule_box.insert("1.0", text)
        schedule_box.configure(state="disabled")

    def step(source):
        try:
            rec = next(source)
        except StopIteration:
            running["on"] = False
            run_btn.configure(state="normal")
            return
        line = (
            f"generation {rec['gen']}   best {rec['best']:.2f}   "
            f"average {rec['average']:.2f}   worst {rec['worst']:.2f}   "
            f"improvement {rec['improvement']}   mutation {rec['mutation']:.6f}"
        )
        if rec["note"]:
            line = line + "\n" + rec["note"]
        status.set(line)
        paint(rec["history"])
        if rec["schedule"] is not None:
            write_schedule(rec["schedule"])
            running["on"] = False
            run_btn.configure(state="normal")
            return
        # ponytail: draw on the window thread. a worker only if a run stalls the window.
        root.after(20, lambda: step(source))

    def start():
        if running["on"]:
            return
        running["on"] = True
        run_btn.configure(state="disabled")
        schedule_box.configure(state="normal")
        schedule_box.delete("1.0", "end")
        schedule_box.configure(state="disabled")
        status.set("Running.")
        step(run_search())

    run_btn = tk.Button(
        bar,
        text="Run",
        command=start,
        bg=green,
        fg=white,
        activebackground=green,
        activeforeground=white,
        relief="solid",
        bd=1,
        highlightthickness=0,
        font=("Segoe UI", 11),
        padx=16,
        pady=6,
    )
    run_btn.pack(side="left")
    tk.Label(
        bar,
        textvariable=status,
        bg=white,
        fg=green,
        font=("Segoe UI", 10),
        justify="left",
        wraplength=560,
    ).pack(side="left", padx=12)

    canvas.pack(fill="x", padx=12, pady=(0, 12))
    schedule_box.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    schedule_box.configure(state="disabled")
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ui":
        show()
    else:
        main()
