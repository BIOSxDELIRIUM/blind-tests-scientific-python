"""Two regressions that the official tests accept, and the same second one in a change they reject, shown by running the old and the changed code. WORK as in pilot.py: python3 cases.py"""
import json, sys
from pathlib import Path
import pilot
T = {t["instance_id"]: t for t in json.loads((Path(__file__).resolve().parent / "tasks.json").read_text())}
UNITS = '''
import xarray as xr
t = xr.DataArray([271.0, 285.0], dims="time", coords={"time": ("time", [0, 6], {"units": "hours"})}, attrs={"units": "degK"})
r = xr.where(t > 280, t, 0, keep_attrs=True)
print("RESULT data:", r.attrs, "| time axis:", r["time"].attrs)
'''
AXES = '''
import xarray as xr
cond = xr.DataArray([True, False], dims=["x"])
x = xr.DataArray([1, 2], dims=["y"])
r = xr.where(cond, x, 0)
print("RESULT", r.dims, r.values.tolist())
'''
for i, who, code in (("pydata__xarray-6461", "gemini-3-pro-high", UNITS), ("pydata__xarray-4687", "gpt-5-2-high", AXES), ("pydata__xarray-4687", "gemini-3-pro-high", AXES)):
    for name, diff in (("old", ""), (who, T[i]["patches"][who]["diff"])):
        tree = pilot.copy(T[i], diff)
        try:
            (tree / "case_x.py").write_text(code)
            rc, out = pilot.sh(pilot.WORK / f"v_{pilot.pack(T[i])}/bin/python", "-B", "case_x.py", cwd=tree, env={"PATH": "/usr/bin:/bin", "HOME": str(tree)})
            print(i, name, [l for l in out.splitlines() if l.startswith("RESULT")] or out[-300:])
        finally:
            pilot.drop(T[i], tree)
