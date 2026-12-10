"""Drop-in replacement for librosa's Viterbi decoder, used by pYIN pitch tracking.

librosa compares every pitch state with every other one at each step (980 x 980). pYIN only allows
small jumps between frames, so most of those comparisons can never win. This version visits only
the allowed jumps, plus the single best "impossible" jump, so the decoded path is the same.
"""
import librosa
import numba
import numpy as np
from scipy.sparse import csc_matrix


@numba.njit(nogil=True, cache=True)
def _decode(log_prob, log_init, ptr, idx, log_trans, log_floor):
    n_steps, n_states = log_prob.shape
    back = np.empty((n_steps, n_states), dtype=np.int32)
    prev = log_prob[0] + log_init
    cur = np.empty(n_states)
    for t in range(1, n_steps):
        top = 0
        for i in range(1, n_states):
            if prev[i] > prev[top]:
                top = i
        floor_value = prev[top] + log_floor
        for j in range(n_states):
            best, arg = floor_value, top
            for k in range(ptr[j], ptr[j + 1]):
                v = prev[idx[k]] + log_trans[k]
                if v > best:
                    best, arg = v, idx[k]
            cur[j] = best + log_prob[t, j]
            back[t, j] = arg
        prev, cur = cur, prev
    states = np.empty(n_steps, dtype=np.int64)
    states[n_steps - 1] = np.argmax(prev)
    for t in range(n_steps - 2, -1, -1):
        states[t] = back[t + 1, states[t + 1]]
    return states


def viterbi(prob, transition, *, p_init=None, return_logp=False):
    if return_logp:
        return _original(prob, transition, p_init=p_init, return_logp=True)
    n_states = transition.shape[0]
    eps = np.finfo(prob.dtype).tiny
    if p_init is None:
        p_init = np.full(n_states, 1.0 / n_states)
    m = csc_matrix(transition)
    m.sort_indices()
    args = (
        np.log(p_init + eps).astype(np.float64),
        m.indptr.astype(np.int64),
        m.indices.astype(np.int64),
        np.log(m.data + eps).astype(np.float64),
        float(np.log(eps)),
    )
    flat = prob.reshape((-1,) + prob.shape[-2:])
    out = [_decode(np.ascontiguousarray(np.log(p.T + eps), dtype=np.float64), *args) for p in flat]
    return np.stack(out).reshape(prob.shape[:-2] + (prob.shape[-1],))


_original = librosa.sequence.viterbi


def install():
    """Make librosa.pyin use the fast decoder."""
    librosa.sequence.viterbi = viterbi
