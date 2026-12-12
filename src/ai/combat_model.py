"""
A small, FAST forward model of the fight, used by the minimax agent to look
ahead. Pure Python (no pygame) so it can be unit-tested and benchmarked.

Why an abstract model instead of simulating the real Fighter objects?
  Search visits thousands of states per decision. The real game steps 60 times
  a second with sprites, rects and animations; copying that thousands of times
  would be far too slow. So we model only what decides a fight:
  positions, health, attack cooldown, hit-stun, blocking and a swing in flight.

Time model (turn based):
  One PLY = PLY_FRAMES game frames and ONE fighter acts in it.
  Side 0 = the AI (maximiser), side 1 = the human (minimiser).
  Both fighters' timers tick every ply.

A fighter's state is a tuple:  (x, hp, cooldown, stun, blocking, swing_pending)
A full state is:               (fighter_0, fighter_1)

Hurdles are passed in as (left, right) pixel intervals. They:
  * stop walking (a fighter's centre can't enter the hurdle +/- half a body)
  * stop swings (a hurdle between the two fighters absorbs the hit)
  * add a JUMP action: hop over a hurdle (<= 2 cells wide) toward the opponent.
    The jumper lands just past it but is AIRBORNE (can't act, can be hit) for
    AIR_FRAMES, which is what makes jumping a real risk the search must weigh.
"""
from src.settings import WIDTH

WAIT, FORWARD, BACK, ATTACK, BLOCK, JUMP = "WAIT", "FORWARD", "BACK", "ATTACK", "BLOCK", "JUMP"

PLY_FRAMES = 5
REACH = 90.0          # centre-to-centre distance where a swing connects
MIN_SEP = 45.0        # fighters can't walk through each other (body width)
ATTACK_READY = 5      # cooldown (frames) at/below which a swing may start
ATTACK_CD = 35        # matches fighter.ATTACK_COOLDOWN
HURT = 12             # matches fighter.HURT_FRAMES
KNOCKBACK = 30.0      # total push from an unblocked hit
BLOCK_PUSH = 8.0
BLOCK_FRACTION = 0.25  # matches fighter.BLOCK_DAMAGE
WALL_L, WALL_R = 22.5, WIDTH - 22.5

HALF_BODY = 22.5      # half a fighter's width
JUMP_REACH = 70.0     # we only start a jump this close to the hurdle's edge
MAX_JUMP_ZONE = 125.0  # widest blocked zone a jump can clear (80px hurdle + body)
AIR_FRAMES = 25       # airborne = helpless for this long

WIN = 10_000.0

X, HP, CD, ST, BL, PE = range(6)

_WAIT_ONLY = (WAIT,)
_SWING_ONLY = (ATTACK,)


def _clamp(x):
    return WALL_L if x < WALL_L else WALL_R if x > WALL_R else x


class CombatModel:
    def __init__(self, speeds, damages, hurdles=()):
        self.speeds = speeds        # (ai_speed, opponent_speed)
        self.damages = damages      # (ai_damage, opponent_damage)
        self.walls = tuple(hurdles)                       # (left, right) px
        self.zones = tuple((l - HALF_BODY, r + HALF_BODY) for l, r in self.walls)

    # ----------------------------------------------------------- geometry

    def _walk(self, x, dx):
        """Move along the floor; hurdles and the arena edge stop us."""
        nx = x + dx
        for zl, zr in self.zones:
            if dx > 0 and x <= zl < nx:
                nx = zl
            elif dx < 0 and x >= zr > nx:
                nx = zr
        return _clamp(nx)

    def _forward_x(self, x, ox, step, direction):
        nx = self._walk(x, direction * step)
        limit = ox - direction * MIN_SEP                 # can't walk through the opponent
        if (nx - limit) * direction > 0:
            nx = limit if (x - limit) * direction <= 0 else x
        return nx

    def _clear(self, x1, x2):
        lo, hi = (x1, x2) if x1 <= x2 else (x2, x1)
        for left, right in self.walls:
            if left < hi and right > lo:
                return False
        return True

    def _jump_target(self, x, direction, ox):
        """Where a jump toward the opponent would land, or None if it can't."""
        for zl, zr in self.zones:
            if zr - zl > MAX_JUMP_ZONE:
                continue                                 # a wall, not a hurdle
            if direction > 0:
                if not (0 <= zl - x <= JUMP_REACH and ox > zl):
                    continue
                land = zr + 5
            else:
                if not (0 <= x - zr <= JUMP_REACH and ox < zr):
                    continue
                land = zl - 5
            if (WALL_L <= land <= WALL_R and abs(land - ox) >= MIN_SEP
                    and not any(a <= land <= b for a, b in self.zones)):
                return land
        return None

    # ------------------------------------------------------------ search API

    def terminal(self, state):
        return state[0][HP] <= 0 or state[1][HP] <= 0

    def actions(self, state, side):
        """Legal actions, ordered best-guess first (good ordering = more pruning)."""
        me, other = state[side], state[1 - side]

        if me[PE]:                                   # a swing is already in flight
            return _SWING_ONLY
        if me[ST] - PLY_FRAMES > 0:                  # still in hit-stun
            return _WAIT_ONLY

        distance = abs(me[X] - other[X])
        toward = 1.0 if other[X] > me[X] else -1.0
        step = self.speeds[side] * PLY_FRAMES
        moves = []

        # swinging from out of reach (or into a hurdle) is pointless, so it isn't considered
        if (distance <= REACH and max(0, me[CD] - PLY_FRAMES) <= ATTACK_READY
                and self._clear(me[X], other[X])):
            moves.append(ATTACK)

        if distance > MIN_SEP + 1:
            if self._forward_x(me[X], other[X], step, toward) != me[X]:
                moves.append(FORWARD)                    # not pinned against a hurdle
            if self.zones and self._jump_target(me[X], toward, other[X]) is not None:
                moves.append(JUMP)

        moves.append(BLOCK)
        moves.append(WAIT)

        if self._walk(me[X], -toward * step) != me[X]:
            moves.append(BACK)

        return moves

    def apply(self, state, side, action):
        """Resolve one ply: `side` performs `action`. Returns the new state."""
        mx, mhp, mcd, mst, mbl, mpe = state[side]
        ox, ohp, ocd, ost, obl, ope = state[1 - side]

        # time passes for both fighters
        mcd = mcd - PLY_FRAMES if mcd > PLY_FRAMES else 0
        ocd = ocd - PLY_FRAMES if ocd > PLY_FRAMES else 0
        mst = mst - PLY_FRAMES if mst > PLY_FRAMES else 0
        ost = ost - PLY_FRAMES if ost > PLY_FRAMES else 0

        direction = 1.0 if ox > mx else -1.0
        step = self.speeds[side] * PLY_FRAMES
        swing = False

        if mst > 0:                                   # stunned: lose the turn
            mpe = False
            mbl = False
        elif mpe:                                     # swing already in flight lands now
            swing = True
            mpe = False
            mbl = False
        elif action == ATTACK:
            mbl = False
            if mcd <= ATTACK_READY:
                swing = True
                mcd = ATTACK_CD
        elif action == FORWARD:
            mbl = False
            mx = self._forward_x(mx, ox, step, direction)
        elif action == BACK:
            mbl = False
            mx = self._walk(mx, -direction * step)
        elif action == JUMP:
            mbl = False
            land = self._jump_target(mx, direction, ox)
            if land is not None:
                mx = land
                mst = AIR_FRAMES                          # airborne: helpless until it lands
        elif action == BLOCK:
            mbl = True
        else:                                         # WAIT
            mbl = False

        if swing and abs(mx - ox) <= REACH and self._clear(mx, ox):
            damage = self.damages[side]
            if obl and ost <= 0:                      # opponent is guarding
                ohp -= damage * BLOCK_FRACTION
                ox = _clamp(ox + direction * BLOCK_PUSH)
            elif ope:                                 # their swing is already in flight:
                ohp -= damage                         # it still lands -> a trade, no cancel
            else:
                ohp -= damage
                ost = HURT                            # hit-stun
                ope = False                           # being hit cancels their swing
                obl = False
                ox = _clamp(ox + direction * KNOCKBACK)
            if ohp < 0:
                ohp = 0

        mine = (mx, mhp, mcd, mst, mbl, mpe)
        theirs = (ox, ohp, ocd, ost, obl, ope)
        return (mine, theirs) if side == 0 else (theirs, mine)

    def evaluate(self, state, remaining):
        """Score from the AI's point of view (bigger = better for the AI).
        `remaining` = plies left unused, so winning EARLIER scores higher
        and losing LATER scores higher."""
        a, b = state

        if a[HP] <= 0 and b[HP] <= 0:
            return 0.0
        if b[HP] <= 0:
            return WIN + remaining
        if a[HP] <= 0:
            return -WIN - remaining

        score = a[HP] - b[HP]                         # health lead dominates

        a_ready = a[CD] <= ATTACK_READY
        b_ready = b[CD] <= ATTACK_READY
        distance = abs(a[X] - b[X])

        if a_ready and not b_ready:                   # we hold the initiative
            score += 3
        elif b_ready and not a_ready:
            score -= 3

        if a[ST] > 0:
            score -= 4
        if b[ST] > 0:
            score += 4

        # spacing: close in when ready, give ground while recovering
        if a_ready:
            score -= 0.02 * distance
        elif b_ready:
            score += 0.02 * min(distance, 150)

        return score
