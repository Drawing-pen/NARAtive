def G(judul):
    return {"grup": judul}


def C(fitur, skenario, input_, expected, metode="Pytest", tes=(), env=None, catatan="", jenis=None):
    return {
        "fitur": fitur, "skenario": skenario, "input": input_, "expected": expected,
        "metode": metode, "tes": tuple(tes), "env": env, "catatan": catatan, "jenis": jenis,
    }


def M(fitur, skenario, input_, expected, catatan="", env=None, jenis=None):
    return C(fitur, skenario, input_, expected, "Manual", (), env, catatan, jenis)


def H(fitur, skenario, input_, expected, catatan="", env=None):
    return M(fitur, skenario, input_, expected, catatan, env, "Happy path")


def S(fitur, skenario, input_, expected, catatan="", env=None):
    return M(fitur, skenario, input_, expected, catatan, env, "Sad path")


def B(fitur, skenario, input_, expected, catatan="", env=None):
    return M(fitur, skenario, input_, expected, catatan, env, "Nilai batas")
