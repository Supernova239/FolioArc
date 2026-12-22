from settings import *
C,PROJECT,STATE=load()
MAIN,FIG,PDF,AUX,BBL=[C[k] for k in ('main','fig','pdf','aux','bbl')]
BASELINE=Path(C['base']) if C['base'] else None
TEX=MAIN.lower().endswith('.tex')
def inputs():
    import scan_project
    deps=set()
    if TEX:scan_project.read_manuscript_text(PROJECT,PROJECT/MAIN,used_deps=deps)
    return sorted({s for s in deps if s.endswith('.tex') and not set(Path(s).parts).intersection({'generated','outputs','_history','.git','BUILD'})})
