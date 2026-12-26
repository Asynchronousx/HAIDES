"""What any program says about itself through its terminal, read from the bytes it writes there: the sequences
(`stream`), what it asks and gets back (`answers`), what it is doing (`program_status`), how to come back to it
(`program_resume`, and `report` for what the two protocols share), what a returning window must be told (`modes`), and
its words made safe to show (`safe_text`). Pure: time and tokens come in as arguments.

A program's words can be the command that waits for a yes, a path or a secret. They are for the person's eyes only:
never in a log, an error text or a file. So no `repr` of what these modules give shows them.
"""
