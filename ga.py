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


def next_pop(pop, scores, mut, both=True):
    # parents stay read only. kids go in a fresh list.
    # both keeps the two children from each cut. one keeps a single child.
    # the next population stays the same size either way.
    best_i = max(range(len(scores)), key=lambda i: scores[i])
    weights = softmax(scores)
    size = len(pop)
    kids = []
    while len(kids) < size:
        parent_a = random.choices(pop, weights=weights, k=1)[0]
        parent_b = random.choices(pop, weights=weights, k=1)[0]
        kid_a, kid_b = cross(parent_a, parent_b)
        kids.append(mutate(kid_a, mut))
        if both and len(kids) < size:
            kids.append(mutate(kid_b, mut))
    # best parent copied as-is so the final generation still holds it.
    kids[0] = list(pop[best_i])
    return kids


def schedule_text(sched, score, order="time", limit=None, title=None):
    # time order is the command line default. the window can switch order and length.
    if title is None:
        title = f"best fitness (final generation): {score:.2f}"
    lines = [title, ""]
    if limit is not None:
        lines.append(f"first {limit} activities")
        lines.append("")
    lines.append(f"{'time':<5}  {'activity':<8}  {'room':<12}  facilitator")
    if order == "activity":
        indexes = list(range(len(ACTS)))
    else:
        indexes = sorted(range(len(ACTS)), key=lambda i: (HOURS[sched[i][1]], ACTS[i]))
    if limit is not None:
        indexes = indexes[:limit]
    for i in indexes:
        rm, tm, fac = sched[i]
        lines.append(f"{tm:<5}  {ACTS[i]:<8}  {rm:<12}  {fac}")
    return "\n".join(lines) + "\n"


def parse_settings(pop_text, mut_text):
    # the handout floor is 250 schedules. mutation is a probability.
    try:
        pop = int(str(pop_text).strip())
        mut = float(str(mut_text).strip())
    except ValueError as err:
        raise ValueError("Population must be a whole number and mutation must be a number.") from err
    if pop < POP:
        raise ValueError(f"Population must be at least {POP}.")
    if not math.isfinite(mut) or mut <= 0 or mut > 1:
        raise ValueError("Mutation must be greater than 0 and at most 1.")
    return pop, mut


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
    check_controls()


def check_controls():
    # population floor, offspring count, schedule order, and a mutation change mid-run.
    state = random.getstate()
    try:
        try:
            parse_settings("249", "0.01")
            raise AssertionError("population below 250 should fail")
        except ValueError:
            pass
        try:
            parse_settings("250", "0")
            raise AssertionError("mutation of 0 should fail")
        except ValueError:
            pass
        pop_size, mut = parse_settings(" 250 ", "0.01")
        assert pop_size == 250 and mut == 0.01

        random.seed(1)
        pop = [rand_sched() for _ in range(4)]
        scores = [1.0, 0.0, 0.5, 0.25]
        both_kids = next_pop(pop, scores, 0.0, both=True)
        one_kids = next_pop(pop, scores, 0.0, both=False)
        assert len(both_kids) == 4
        assert len(one_kids) == 4
        assert both_kids[0] == list(pop[0])
        assert one_kids[0] == list(pop[0])

        text = schedule_text(pop[0], 1.25, order="activity", limit=6, title="t")
        names = [line[7:15].strip() for line in text.splitlines() if line[7:15].strip() in INFO]
        assert names == ACTS[:6]
        assert text.startswith("t\n")
        assert "first 6 activities" in text

        timed = schedule_text(pop[0], 1.25, order="time")
        times = []
        for line in timed.splitlines():
            if line[7:15].strip() in INFO:
                times.append(HOURS[line[:5].strip()])
        assert times == sorted(times)

        control = {"override": None}
        search = run_search(pop_size=250, mut_start=0.02, control=control)
        first = next(search)
        assert first["mutation"] == 0.02
        assert first["next_mutation"] == 0.02
        assert len(first["best_sched"]) == len(ACTS)
        control["override"] = 0.2
        second = next(search)
        assert second["mutation"] == 0.2
        search.close()
    finally:
        random.setstate(state)


def run_search(pop_size=POP, mut_start=MUT_START, both=True, control=None):
    # one generation at a time. the command line and the window both read this.
    # ponytail: one mutation rate for the whole population. per activity rates if a gene is stuck.
    # control["override"] is a rate the window sets for the next generation.
    pop = [rand_sched() for _ in range(pop_size)]
    mut = mut_start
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
        avg = sum(scores) / len(scores)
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
            note = f"hit {MAX_GENS} generations. stopping."
            done = True
        elif gen >= MIN_GENS and stall >= STALL_NEED:
            # after 100 generations, a flat streak cuts mutation in half. 4 cuts, then we stop.
            if halves >= MAX_HALVES:
                note = (
                    f"mutation already cut {MAX_HALVES} times and improvement is still under 1%. "
                    "stopping."
                )
                done = True
            else:
                mut = mut / 2
                halves += 1
                stall = 0
                note = (
                    f"improvement under 1% for {STALL_NEED} generations. "
                    f"mutation cut to {mut:.6f}"
                )

        best_i = max(range(len(scores)), key=lambda i: scores[i])
        schedule = None
        if done:
            schedule = schedule_text(pop[best_i], scores[best_i])

        yield {
            "gen": gen,
            "best": best,
            "average": avg,
            "worst": worst,
            "improvement": gain_txt,
            "mutation": shown_mut,
            "next_mutation": mut,
            "note": note,
            "history": history,
            "best_sched": list(pop[best_i]),
            "schedule": schedule,
        }
        if done:
            return
        # a window edit lands while this yield is paused, before the next children are built.
        if control is not None and control.get("override") is not None:
            mut = float(control["override"])
            control["override"] = None
        prev_avg = avg
        pop = next_pop(pop, scores, mut, both=both)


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
    # the window is the bonus surface: method, runtime controls, mutation, live plot.
    import tkinter as tk

    self_check()
    white = "#ffffff"
    green = "#146c36"
    root = tk.Tk()
    root.title("SLA schedule")
    root.configure(bg=white)
    root.geometry("880x740")
    root.minsize(880, 640)

    status = tk.StringVar(value="Ready.")
    offspring = tk.StringVar(value="both")
    order = tk.StringVar(value="time")
    show_n = tk.StringVar(value="all")
    pop_var = tk.StringVar(value=str(POP))
    mut_var = tk.StringVar(value=f"{MUT_START:.6f}")
    live_mut = tk.StringVar(value=f"{MUT_START:.6f}")
    running = {"on": False}
    control = {"override": None}
    last = {"history": [], "rec": None, "settled": False, "halt": False}

    def heading(parent, text):
        tk.Label(
            parent,
            text=text,
            bg=white,
            fg=green,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 8))

    def radio(parent, text, variable, value):
        btn = tk.Radiobutton(
            parent,
            text=text,
            variable=variable,
            value=value,
            bg=white,
            fg=green,
            activebackground=white,
            activeforeground=green,
            selectcolor=green,
            highlightthickness=0,
            font=("Segoe UI", 10),
        )
        btn.pack(side="left", padx=(0, 10))
        return btn

    def entry(parent, variable, width):
        box = tk.Entry(
            parent,
            textvariable=variable,
            width=width,
            bg=white,
            fg=green,
            insertbackground=green,
            relief="solid",
            bd=1,
            highlightthickness=0,
            font=("Consolas", 11),
        )
        box.pack(side="left", padx=(0, 8))
        return box

    def button(parent, text, filled):
        if filled:
            bg, fg = green, white
            active_bg, active_fg = green, white
        else:
            bg, fg = white, green
            active_bg, active_fg = white, green
        btn = tk.Button(
            parent,
            text=text,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=active_fg,
            relief="solid",
            bd=1,
            highlightthickness=0,
            font=("Segoe UI", 11),
            padx=16,
            pady=6,
        )
        btn.pack(side="left", padx=(0, 8))
        return btn

    method_row = tk.Frame(root, bg=white)
    runtime_row = tk.Frame(root, bg=white)
    mutation_row = tk.Frame(root, bg=white)
    status_row = tk.Frame(root, bg=white)

    heading(method_row, "Method")
    both_btn = radio(method_row, "Both offspring", offspring, "both")
    one_btn = radio(method_row, "One offspring", offspring, "one")
    time_btn = radio(method_row, "By time", order, "time")
    activity_btn = radio(method_row, "By activity", order, "activity")
    all_btn = radio(method_row, "All activities", show_n, "all")
    six_btn = radio(method_row, "First 6", show_n, "six")

    heading(runtime_row, "Runtime")
    tk.Label(
        runtime_row,
        text=f"Population (at least {POP})",
        bg=white,
        fg=green,
        font=("Segoe UI", 10),
    ).pack(side="left", padx=(0, 8))
    pop_entry = entry(runtime_row, pop_var, 6)
    run_btn = button(runtime_row, "Run", filled=True)
    stop_btn = button(runtime_row, "Stop", filled=False)

    heading(mutation_row, "Mutation")
    mut_entry = entry(mutation_row, mut_var, 10)
    apply_btn = button(mutation_row, "Apply", filled=False)
    tk.Label(
        mutation_row,
        text="Next generation",
        bg=white,
        fg=green,
        font=("Segoe UI", 10),
    ).pack(side="left", padx=(8, 8))
    tk.Label(
        mutation_row,
        textvariable=live_mut,
        bg=white,
        fg=green,
        font=("Consolas", 11),
    ).pack(side="left")

    tk.Label(
        status_row,
        textvariable=status,
        bg=white,
        fg=green,
        font=("Segoe UI", 10),
        justify="left",
        wraplength=840,
    ).pack(side="left", fill="x")

    fitness_label = tk.Label(
        root,
        text="Fitness over generations",
        bg=white,
        fg=green,
        font=("Segoe UI", 10, "bold"),
    )
    canvas = tk.Canvas(
        root,
        bg=white,
        height=220,
        highlightthickness=1,
        highlightbackground=green,
    )
    schedule_box = tk.Text(
        root,
        bg=white,
        fg=green,
        height=14,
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
            width = 840
        if height < 20:
            height = 220
        left, top, right, bottom = 48, 28, 12, 16
        rule = "#d9ead3"
        legend = (("best", green), ("average", "#3d9a56"), ("worst", "#8fbc8f"))
        x = left
        for name, color in legend:
            canvas.create_line(x, 14, x + 18, 14, fill=color, width=2)
            canvas.create_text(x + 22, 14, text=name, anchor="w", fill=green, font=("Segoe UI", 9))
            x += 36 + 7 * len(name)
        for i in range(5):
            y = top + i * (height - top - bottom) / 4
            canvas.create_line(left, y, width - right, y, fill=rule)
        if len(history) < 1:
            return
        worsts = [row[2] for row in history]
        lo = min(worsts)
        hi = max(row[0] for row in history)
        if hi == lo:
            hi = lo + 1.0
        canvas.create_text(4, top, text=f"{hi:.1f}", anchor="nw", fill=green, font=("Segoe UI", 8))
        canvas.create_text(4, height - bottom, text=f"{lo:.1f}", anchor="sw", fill=green, font=("Segoe UI", 8))
        count = len(history)
        plot_w = width - left - right
        plot_h = height - top - bottom

        def point(index, value):
            if count == 1:
                px = left
            else:
                px = left + index * plot_w / (count - 1)
            t = (value - lo) / (hi - lo)
            py = (height - bottom) - t * plot_h
            return px, py

        def stroke(series, color):
            pts = []
            for index, value in enumerate(series):
                px, py = point(index, value)
                pts.extend((px, py))
            if len(pts) >= 4:
                canvas.create_line(*pts, fill=color, width=2)
            else:
                px, py = pts
                canvas.create_rectangle(px - 2, py - 2, px + 2, py + 2, outline=color, fill=color)

        stroke([row[2] for row in history], "#8fbc8f")
        stroke([row[1] for row in history], "#3d9a56")
        stroke([row[0] for row in history], green)

    def on_resize(event):
        if event.widget is canvas and last["history"]:
            paint(last["history"])

    canvas.bind("<Configure>", on_resize)

    def view_text(rec):
        limit = 6 if show_n.get() == "six" else None
        if last.get("halt"):
            title = f"best fitness (stopped at generation {rec['gen']}): {rec['best']:.2f}"
        elif last.get("settled"):
            title = f"best fitness (final generation): {rec['best']:.2f}"
        else:
            title = f"best fitness (generation {rec['gen']}): {rec['best']:.2f}"
        return schedule_text(rec["best_sched"], rec["best"], order=order.get(), limit=limit, title=title)

    def put_text(text, save):
        schedule_box.configure(state="normal")
        schedule_box.delete("1.0", "end")
        schedule_box.insert("1.0", text)
        schedule_box.configure(state="disabled")
        if save:
            Path(__file__).with_name("schedule.txt").write_text(text, encoding="utf-8")

    def refresh_view():
        rec = last.get("rec")
        if rec is None:
            return
        put_text(view_text(rec), save=bool(last.get("settled")))

    def set_controls(is_running):
        run_state = "disabled" if is_running else "normal"
        run_btn.configure(state=run_state)
        stop_btn.configure(state="normal" if is_running else "disabled")
        pop_entry.configure(state=run_state)
        both_btn.configure(state=run_state)
        one_btn.configure(state=run_state)

    def entry_has_focus():
        try:
            return root.focus_get() is mut_entry
        except tk.TclError:
            return False

    def sync_mut(value):
        live_mut.set(f"{value:.6f}")
        if entry_has_focus() or control.get("override") is not None:
            return
        mut_var.set(f"{value:.6f}")

    def apply_mut():
        try:
            _pop, mut = parse_settings(str(POP), mut_var.get())
        except ValueError as err:
            status.set(str(err))
            return
        mut_var.set(f"{mut:.6f}")
        live_mut.set(f"{mut:.6f}")
        if running["on"]:
            control["override"] = mut
            status.set(f"Next generation mutation set to {mut:.6f}.")

    def settle(halt):
        if last.get("settled"):
            return
        running["on"] = False
        last["settled"] = True
        last["halt"] = halt
        set_controls(False)
        rec = last.get("rec")
        if rec is None:
            status.set("Stopped.")
            return
        put_text(view_text(rec), save=True)
        extra = "Stopped. Best schedule so far is in schedule.txt."
        if not halt:
            extra = "Schedule written to schedule.txt."
        status.set(status.get() + "\n" + extra)

    def step(source):
        if not running["on"]:
            settle(halt=True)
            return
        try:
            rec = next(source)
        except StopIteration:
            running["on"] = False
            set_controls(False)
            return
        last["rec"] = rec
        line = (
            f"generation {rec['gen']}   best {rec['best']:.2f}   "
            f"average {rec['average']:.2f}   worst {rec['worst']:.2f}   "
            f"improvement {rec['improvement']}   mutation {rec['mutation']:.6f}"
        )
        if rec["note"]:
            line = line + "\n" + rec["note"]
        status.set(line)
        paint(rec["history"])
        put_text(view_text(rec), save=False)
        if control.get("override") is None:
            sync_mut(rec["next_mutation"])
        if rec["schedule"] is not None:
            settle(halt=False)
            return
        if not running["on"]:
            settle(halt=True)
            return
        # ponytail: draw on the window thread. a worker only if a run stalls the window.
        root.after(20, lambda: step(source))

    def start():
        if running["on"]:
            return
        try:
            pop_size, mut_start = parse_settings(pop_var.get(), mut_var.get())
        except ValueError as err:
            status.set(str(err))
            return
        mut_var.set(f"{mut_start:.6f}")
        live_mut.set(f"{mut_start:.6f}")
        running["on"] = True
        control["override"] = None
        last["rec"] = None
        last["history"] = []
        last["settled"] = False
        last["halt"] = False
        set_controls(True)
        schedule_box.configure(state="normal")
        schedule_box.delete("1.0", "end")
        schedule_box.configure(state="disabled")
        paint([])
        status.set("Running.")
        step(
            run_search(
                pop_size=pop_size,
                mut_start=mut_start,
                both=offspring.get() == "both",
                control=control,
            )
        )

    def stop():
        if running["on"]:
            running["on"] = False

    run_btn.configure(command=start)
    stop_btn.configure(command=stop)
    apply_btn.configure(command=apply_mut)
    for btn in (both_btn, one_btn, time_btn, activity_btn, all_btn, six_btn):
        btn.configure(command=refresh_view)
    mut_entry.bind("<Return>", lambda _event: apply_mut())
    stop_btn.configure(state="disabled")

    method_row.pack(fill="x", padx=12, pady=(12, 4))
    runtime_row.pack(fill="x", padx=12, pady=4)
    mutation_row.pack(fill="x", padx=12, pady=4)
    status_row.pack(fill="x", padx=12, pady=(4, 0))
    fitness_label.pack(anchor="w", padx=12, pady=(8, 4))
    canvas.pack(fill="x", padx=12, pady=(0, 8))
    schedule_box.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    schedule_box.configure(state="disabled")
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ui":
        show()
    else:
        main()
