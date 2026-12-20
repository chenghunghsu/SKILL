from install import args, checked, exclusive, fingerprint, require, restore
import json


def main():
    options=args('Revert the last installation, without overwriting subsequent edits')
    home=options.home.resolve()
    with exclusive(home):
        base=home/'.ai-workflow/transactions'
        candidates=sorted((p for p in base.iterdir() if not p.is_symlink() and p.resolve().parent==base
                           and (p/'changes.json').is_file() and not (p/'rolled-back').exists()),
                          key=lambda p:(p/'changes.json').stat().st_mtime_ns)
        require(candidates,'No completed installation to roll back')
        snap=candidates[-1]
        rows=json.loads((snap/'changes.json').read_bytes())
        for r in rows:
            present=fingerprint(checked(home,r['rel']))
            require(present in (r['before'],r['after']) or
                    (present is None and (r['before'] or '').startswith('link:')),'changed: '+r['rel'])
        print('Recovery point:',snap.name, 'files:',len(rows))
        if options.apply:
            restore(home,snap,rows)
            (snap/'rolled-back').touch()


if __name__=='__main__':
    main()
