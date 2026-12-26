"""Regression tests for the live phase clock and compact label placement."""

from artisanlib.live_phases import label_position, phase_intervals


def test_foreground_clock() -> None:
    times = [0,60,300,480,660]
    marks = [-1,0,0,0,0,0,0,0]
    assert not phase_intervals(times,marks,30)
    marks[0] = 1
    assert not phase_intervals(times,marks,60)
    assert phase_intervals(times,marks,90) == [(0,60,90)]
    marks[1] = 2
    assert phase_intervals(times,marks,301) == [(0,60,300),(1,300,301)]
    marks[2] = 3
    spans = [(0,60,300),(1,300,480),(2,480,490)]
    assert phase_intervals(times,marks,490) == spans
    marks[6] = 4
    assert not phase_intervals(times,marks,670)
    marks[6] = 0
    assert phase_intervals(times,marks,670)[-1] == (2,480,670)


def test_corrected_markers() -> None:
    times = [0,240,420]
    marks = [0,0,2,0,0,0,0,0]
    assert phase_intervals(times,marks,430) == [(2,420,430)]
    marks[1] = 1
    assert phase_intervals(times,marks,430)[0] == (0,0,240)
    times[1] = 210
    assert phase_intervals(times,marks,430)[1] == (1,210,420)
    marks[2] = 9
    assert not phase_intervals(times,marks,430)


def test_label_moves_inside_when_it_fits() -> None:
    assert label_position(0,300,160,80,active=True) == ('outside',False)
    assert label_position(159,200,160,80,active=True) == ('outside',False)
    assert label_position(160,200,160,80,active=True) == ('inside',False)


def test_narrow_chart() -> None:
    assert label_position(10,100,160,80,active=True) == ('outside',True)
    assert label_position(10,20,160,80,active=True) == ('edge',True)
    assert label_position(90,20,160,80,active=True) == ('inside',True)
    assert label_position(10,200,160,80,active=False) == ('hidden',True)
