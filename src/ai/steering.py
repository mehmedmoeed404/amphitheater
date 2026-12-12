"""Low-level helper shared by the agents: when to press jump."""

JUMP_GAP_MAX = 45     # start the jump when the hurdle is this close (px between edges)


def hurdle_to_cross(me_rect, target_x, solids):
    """The solid hurdle between me and target_x, nearest first (or None)."""
    ahead = [
        w for w in solids
        if me_rect.centerx < w.centerx < target_x or target_x < w.centerx < me_rect.centerx
    ]
    if not ahead:
        return None
    return min(ahead, key=lambda w: abs(w.centerx - me_rect.centerx))


def should_jump(me, target_x, solids):
    """True when we're heading for target_x, a hurdle is in the way, and we're
    close enough to clear it. Works from touching distance up to JUMP_GAP_MAX:
    a jump rises above the hurdle top before the body reaches it."""
    if not me.on_ground:
        return False

    wall = hurdle_to_cross(me.rect, target_x, solids)
    if wall is None:
        return False

    gap = wall.left - me.rect.right if target_x > me.rect.centerx else me.rect.left - wall.right
    return 0 <= gap <= JUMP_GAP_MAX
