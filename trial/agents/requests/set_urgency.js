// The model reads, this code counts. The rule:
//   urgent    live and viewers see something wrong, or due today or tomorrow
//   standard  due in 2 or 3 days
//   low       due in 4 days or more, or no deadline
const said = $json.output || {};
const form = $('Normalize Request').item.json;

// A real calendar date as a day number, or null. Date.UTC keeps clock changes out of the count.
function dayNumber(text) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(text || '').trim());
  if (!m) return null;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  const real = d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3];
  return real ? d.getTime() / 86400000 : null;
}

const today = dayNumber(form.reference_date);
if (today === null) throw new Error('Set Urgency: reference_date is not a date: ' + form.reference_date);

const inField = dayNumber(form.needed_by);
const inText = dayNumber(said.deadline_in_text);
const due = inField !== null ? inField : inText;          // the form's own date field wins
const days = due === null ? null : due - today;
const seen = said.viewers_see === 'broken_or_wrong' && !/^No\b/.test(String(form.is_live));   // "Not sure" is not a No

let urgency, why;
if (seen) {
  urgency = 'urgent';
  why = 'viewers see something wrong';
} else if (days === null) {
  urgency = 'low';
  why = 'no deadline';
} else {
  urgency = days <= 1 ? 'urgent' : days <= 3 ? 'standard' : 'low';
  why = days < 0 ? `the deadline passed ${-days} day(s) ago`
    : days === 0 ? 'due today' : `due in ${days} day(s)`;
  why += inField !== null ? ', from the date field' : ', from the text';
}

// Things the person at the Slack gate should know.
const notes = [];
if (inField !== null && inText !== null && inField !== inText) notes.push(`the text says ${said.deadline_in_text}`);
if (inText === null && !/^(none)?$/i.test(String(said.deadline_in_text || '').trim())) notes.push(`could not read the deadline "${said.deadline_in_text}"`);
if (inField === null && !/^(\(not stated\))?$/.test(String(form.needed_by || '').trim())) notes.push(`could not read the date field "${form.needed_by}"`);

return {
  json: {
    output: {
      ...said,
      urgency,
      days_to_deadline: days,
      reasoning: `${said.reasoning || ''} Urgency by code: ${why}${notes.length ? '. CHECK: ' + notes.join('; ') : ''}.`.trim(),
    },
  },
};
