"""The triage agent, with its rules as code, so that a rule or a lookup can be broken on purpose.

    see(facts)          what the lookups tell the agent about one row. Unbroken: everything, as it is
    rules.decide(facts) what the rule table says to do

A broken copy answers a row like this. If the break changes what the rules say for that row, the copy gives the changed
verdict. If it doesn't, the copy gives the reply the real agent gave on December 24. So the real agent's own mistakes
stay in, and the break lands exactly on the rows it would touch.
"""


_looked_up = {}      # what the lookups said before, so that nothing is looked up twice


def see(facts):
    key = facts["code"]
    if key not in _looked_up:
        _looked_up[key] = dict(facts)
    return dict(_looked_up[key])
