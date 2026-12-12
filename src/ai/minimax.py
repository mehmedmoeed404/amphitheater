"""Generic minimax and alpha-beta search over a model with:
   terminal(state), actions(state, side), apply(state, side, action), evaluate(state, remaining)
Side 0 maximises, side 1 minimises."""
import math


class SearchStats:
    __slots__ = ("nodes", "cutoffs")

    def __init__(self):
        self.nodes = 0
        self.cutoffs = 0


def minimax_value(model, state, depth, side, stats):
    """Plain minimax: explores EVERY branch."""
    stats.nodes += 1

    if depth == 0 or model.terminal(state):
        return model.evaluate(state, depth)

    if side == 0:
        best = -math.inf
        for action in model.actions(state, 0):
            value = minimax_value(model, model.apply(state, 0, action), depth - 1, 1, stats)
            if value > best:
                best = value
        return best

    best = math.inf
    for action in model.actions(state, 1):
        value = minimax_value(model, model.apply(state, 1, action), depth - 1, 0, stats)
        if value < best:
            best = value
    return best


def alphabeta_value(model, state, depth, alpha, beta, side, stats):
    """Same result as minimax_value, but skips branches that cannot change it.

    alpha = best score the maximiser can already guarantee
    beta  = best score the minimiser can already guarantee
    once alpha >= beta the rest of this node's children are irrelevant."""
    stats.nodes += 1

    if depth == 0 or model.terminal(state):
        return model.evaluate(state, depth)

    if side == 0:
        best = -math.inf
        for action in model.actions(state, 0):
            value = alphabeta_value(
                model, model.apply(state, 0, action), depth - 1, alpha, beta, 1, stats
            )
            if value > best:
                best = value
            if best > alpha:
                alpha = best
            if alpha >= beta:
                stats.cutoffs += 1
                break
        return best

    best = math.inf
    for action in model.actions(state, 1):
        value = alphabeta_value(
            model, model.apply(state, 1, action), depth - 1, alpha, beta, 0, stats
        )
        if value < best:
            best = value
        if best < beta:
            beta = best
        if alpha >= beta:
            stats.cutoffs += 1
            break
    return best


def best_action(model, state, depth, use_alpha_beta=True):
    """Search from the root (AI to move). Returns (action, value, stats).
    Ties go to the first action in the model's ordering, for BOTH algorithms,
    so they always pick the same move."""
    stats = SearchStats()
    stats.nodes += 1

    best_move, best_value = None, -math.inf
    alpha = -math.inf

    for action in model.actions(state, 0):
        child = model.apply(state, 0, action)

        if use_alpha_beta:
            value = alphabeta_value(model, child, depth - 1, alpha, math.inf, 1, stats)
        else:
            value = minimax_value(model, child, depth - 1, 1, stats)

        if value > best_value:
            best_value, best_move = value, action
        if best_value > alpha:
            alpha = best_value

    return best_move, best_value, stats
