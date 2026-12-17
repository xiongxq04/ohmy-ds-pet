import pytest
from ds_km_pet.controller import Motion


@pytest.mark.parametrize("interval,expected", [(500,20), (200,50), (100,100), (50,126)])
def test_ten_seconds(interval, expected):
    m = Motion()
    starts = []
    for t in range(10251):
        if t < 10000 and t % interval == 0:
            m.beat(t)
        m.tick(t)
        if m.last == t:
            starts.append(t)
            assert m.started[(len(starts)-1) % 2] == t
        if t == 5000:
            assert m.fast == (interval <= 100)
    assert len(starts) == expected
    assert min(b-a for a,b in zip(starts, starts[1:])) >= 80
    assert m.pose(10000-interval+200) == (0,0)
    m.tick(11000)
    assert not m.fast


def test_near_blink_and_rearm():
    m = Motion()
    def move(t, distance):
        m.pointer(t, (distance,0), distance,0,100,50)
    move(0,54)
    move(249,54)
    assert not m.near
    move(250,54)
    assert m.near and m.blink_until == 390
    for t in range(300,900,100):
        move(t,70)
        move(t+50,54)
        assert m.blink_until == 390
    move(1000,76)
    move(1100,50)
    move(3249,50)
    assert not m.near
    move(3250,50)
    assert m.near and m.blink_until == 3390


def test_sleep_wake_motion_and_smile():
    m = Motion()
    m.expression(60000, 1, False)
    assert not m.asleep
    assert m.expression(60001, 1, True).lids == "closed" and m.asleep
    m.beat(60002)
    assert m.pose(60002)[0] > 0
    assert m.expression(60002,1,True).lids == "open"
    m.pointer(60452,(0,0),200,0,100,500)
    assert m.expression(60452,50,True).typing == "hover"
    assert m.pointer(62002,(1,0),200,0,100,600)[0] < .01
    assert m.expression(62002,50,True).typing == "rest"
    m.click(63000)
    assert m.expression(63599,1,True).smile
    assert not m.expression(63600,1,True).smile
    assert m.last_input == 60002


def test_gaze_while_typing():
    m = Motion()
    for t in range(0,10000,200):
        m.beat(t)
        m.blink(t)
        x = 120 if t % 400 else -120
        m.pointer(t+60,(x,0),x,0,240,200)
        assert m.expression(t+60,60,True).lids == "closed"
        face = m.expression(t+150,90,True)
        assert face.lids == "open" and m.x*x > 0 and abs(face.tilt) <= 2.5
        assert m.started[(t//200)%2] == t


@pytest.mark.parametrize("width", [158, 226, 362])
def test_only_nearby_motion_wakes_pet(width):
    m = Motion()
    m.expression(60000, 100, True)
    for t, x in [(60100, width), (60200, -width), (60300, width * .76)]:
        assert m.pointer(t, (x, 0), x, 0, width, 100) == (0, 0)
        assert m.cursor is None and m.asleep and m.activity == 0
    x = width * .75
    assert m.pointer(60400, (x, 0), x, 0, width, 100)[0] > 0
    assert not m.asleep and m.activity == 60400
    m.pointer(60500, (20, 0), 20, 0, width, 100)
    m.pointer(60800, (20, 0), 20, 0, width, 300)
    assert m.near
    for t in range(60900, 61500, 100):
        x = -width if t % 200 else width
        prev = m.x
        m.pointer(t, (x, 0), x, 0, width, 100)
        assert 0 <= m.x < prev and not m.near and m.entered is None
    assert m.x < .001 and m.activity == 60500 and m.cursor is None


def test_whale_grip_release_and_recovery():
    m = Motion()
    def sample(t,x):
        m.pointer(t, (x,0), x,0,226,25)
        return m.expression(t,25,True,whale=True)
    assert sample(0, 80).grip == 0
    assert sample(25, 65).grip == 0
    for t in range(50,301,25):
        face = sample(t, t%80)
    assert face.grip > .9
    m.mouse(301,4)
    assert sample(350, 55).wheel < 0
    for t in range(375,1101,25):
        face = sample(t,500)
    assert face.grip == face.wheel == 0
    m.beat(1200, 2)
    assert sample(1250, 500).lean > 0
    assert sample(1900, 500).lean < 0
    assert sample(2300, 500).lean == 0


def test_fast_fin_and_quiet():
    m = Motion()
    for t in range(0,800,100):
        m.beat(t, 5)
    assert abs(m.expression(705,5,True,True).fin) > 5
    quiet = m.expression(710,5,True,True,True)
    assert quiet.fast and quiet.lean == quiet.fin == quiet.lift == 0
    assert m.pose(745) == (1,0)


def test_rebound_switch_and_interruption():
    m = Motion()
    m.beat(1000,0)
    before = m.expression(1725,16,True,True)
    assert before.lean == -.75
    m.beat(1725,0)
    assert m.expression(1725,0,True,True).lift == before.lift
    assert m.expression(1845,120,True,True).lean > .8
    assert m.expression(2450,16,True,True,rebound=False).lean == 0
    assert m.expression(2450,16,True,True,quiet=True).quiet


def test_whale_mouse_to_space_has_no_first_frame_jump():
    m = Motion()
    for t in range(0,501,16):
        m.pointer(t,(t%80,0),t%80,0,226,16)
        before = m.expression(t,16,True,True)
    assert before.grip > .95
    m.beat(500,6,57)
    assert m.pose(500) == (0,0)
    assert m.expression(500,32,True,True).grip == before.grip
    last = 0
    for t in range(508,589,8):
        depth = m.pose(t)[1]
        face = m.expression(t,8,True,True)
        assert last < depth <= last+.14
        assert abs(depth+face.grip-1)<.01
        last = depth
    assert depth == 1 and face.grip == 0 and face.targets == (None,57)
    assert m.pose(668) == (0,0) and m.targets == [None,None]
    assert m.release is None


def test_whale_hair_lags_and_settles():
    motion = Motion()
    motion.x = 1
    assert motion.expression(32,32,True,True).sway > 0
    for now in range(64,1600,32):
        face = motion.expression(now,32,True,True)
    assert face.sway == 0
    motion.x = -1
    assert motion.expression(1600,32,True,True).sway < 0
    assert motion.expression(1632,32,True,True,quiet=True).sway == 0
