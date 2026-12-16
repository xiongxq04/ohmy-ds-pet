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
        x = 600 if t % 400 else -600
        m.pointer(t+60,(x,0),x,0,240,200)
        assert m.expression(t+60,60,True).lids == "closed"
        face = m.expression(t+150,90,True)
        assert face.lids == "open" and m.x*x > 0 and abs(face.tilt) <= 2.5
        assert m.started[(t//200)%2] == t
