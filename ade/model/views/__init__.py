"""What makes the pieces of a file's formatted view: one module a view, each a pure function from the file's text to plain
values that travel to the page (`shape.Maker`). None knows another's data, a session, the disk or the network. Which files
take which one is a row of `model.file_views.TABLE`, and nothing else.
"""
