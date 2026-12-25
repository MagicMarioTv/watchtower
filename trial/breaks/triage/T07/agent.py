"""The triage agent, with its rules as code, so that a rule or a lookup can be broken on purpose.

    see(facts)          what the lookups tell the agent about one row. Unbroken: everything, as it is
    rules.decide(facts) what the rule table says to do

A broken copy answers a row like this. If the break changes what the rules say for that row, the copy gives the changed
verdict. If it doesn't, the copy gives the reply the real agent gave on December 24. So the real agent's own mistakes
stay in, and the break lands exactly on the rows it would touch.
"""


def see(facts):
    seen = dict(facts)
    seen["days"] = 0 - facts["days"]      # today minus the start date
    return seen
