"""the fake tree the atspi tests read: no guest, no pyatspi, no bus.

a node is whatever the walk needs: a name, a role, a set of states and children. that is the whole
contract, which is why the reader can be tested without a phone or a desktop anywhere near it.
"""


class Node:
    def __init__(self, name="", role="", states=(), children=()):
        self.name = name
        self.role = role
        self.states = set(states)
        self.children = list(children)


def tab(title, selected=False, showing=True):
    states = ["showing"] if showing else []
    if selected:
        states.append("selected")
    return Node(name=title, role="page tab", states=states)


def strip(*tabs):
    return Node(name="", role="page tab list", children=list(tabs))


def browser(*tabs, name="Chromium"):
    return Node(name=name, role="frame", children=[strip(*tabs)])


def desktop(*apps):
    return Node(name="", role="desktop", children=list(apps))
