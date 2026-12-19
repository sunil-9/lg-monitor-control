import sys

if sys.argv[1:] == ["panel"]:
    import panel
    sys.exit(panel.main())
if len(sys.argv) > 1:
    import cli
    sys.exit(cli.main(sys.argv[1:]))

from window import App
sys.exit(App().run(None))
