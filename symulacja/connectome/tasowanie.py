"""Losowe sieci o tych samych własnościach co prawdziwa."""
import numpy as np
from scipy import sparse


def shuffle(m, seed, groups=None):
    """Losowe połączenia z dokładnie zachowanymi: liczbą wejść i wyjść każdego neuronu,
    siłami i znakami jego wejść (bilans pobudzenia i hamowania) oraz znakiem neuronów.
    Zamieniane są tylko źródła połączeń o tym samym znaku; z groups także między tymi
    samymi klasami neuronów."""
    rng = np.random.default_rng(10_000 + seed)
    m = m.tocsr(); pre = m.indices
    key = (m.data < 0).astype(np.int64)
    if groups is not None:
        post = np.repeat(np.arange(m.shape[0]), np.diff(m.indptr)); k = int(groups.max()) + 1
        key = key * k * k + groups[post].astype(np.int64) * k + groups[pre]
    out = pre.copy()
    out[np.argsort(key, kind="stable")] = pre[np.lexsort((rng.random(len(pre)), key))]
    r = sparse.csr_matrix((m.data.copy(), out, m.indptr.copy()), shape=m.shape)
    r.sum_duplicates(); r.sort_indices()
    return r
