from install import args, checked, exclusive, fingerprint, require, restore
import json


def main():
    options=args('Revert the last installation, without overwriting subsequent edits')
    home=options.home.resolve()
    with exclusive(home):
        base=home/'.ai-workflow/transactions'
        candidates=sorted((p for p in base.iterdir() if (p/'complete').is_file()
                           and not (p/'rolled-back').exists()),key=lambda p:(p/'complete').stat().st_mtime_ns)
        require(candidates,'No completed installation to roll back')
        snap=candidates[-1]
        rows=json.loads((snap/'changes.json').read_bytes())
        for r in rows:
            require(fingerprint(checked(home,r['rel']))==r['after'],'changed: '+r['rel'])
        print('Recovery point:',snap.name, 'files:',len(rows))
        if options.apply:
            restore(home,snap,rows)
            (snap/'rolled-back').touch()


if __name__=='__main__':
    main()
