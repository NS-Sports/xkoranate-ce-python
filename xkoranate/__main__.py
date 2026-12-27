from xkoranate import crashlog

if __name__ == "__main__":
    crashlog.setup()  # before the import, so a failure there is logged too

    from xkoranate.main import main

    main()
