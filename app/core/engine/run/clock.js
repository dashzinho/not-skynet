// The one clock. What runs by itself at a time hangs here, and nothing else in the app keeps time for such a job: the
// schedule, the small checks, reminders, the watches, new messages, getting ready, the close of the day, the nightly tidy,
// the brain's hour of reading. It looks every five seconds which of them are due. A job that throws is written in the log
// and stops neither the others nor the clock.
//   - it counts the time that went by, not the time of day: a clock that is changed neither holds a job up nor starts it
//   - after a PC slept, what came due meanwhile runs once, at the first look
//   - what a job does at an hour of the day (a time in the schedule, a reminder) it reads anew each time it is called, so
//     a changed time counts at once
// What only keeps a part of the app alive (the voice's level, the screen, the health checks) is no job and stays with its part.
'use strict';
const STEP = 5000;
const clocks = new WeakMap();          // the app -> its jobs (one app, one clock)

function start(J) {
  const jobs = [];
  let seen = performance.now();
  const timer = setInterval(() => {
    const now = performance.now(), gone = Math.max(STEP, now - seen);
    seen = now;
    for (const j of jobs) {
      j.left -= gone;
      if (j.left <= 0) { j.left = j.every; go(j); }
    }
  }, STEP);
  if (timer.unref) timer.unref();
  async function go(j) { try { await j.run(); } catch (e) { J.log(`${j.name} error ${(e && e.message) || e}`); } }
  return jobs;
}

// run it every so many seconds, for the first time after `first`
function every(J, name, seconds, run, first = seconds) {
  if (!clocks.has(J)) clocks.set(J, start(J));
  clocks.get(J).push({ name, every: seconds * 1000, left: first * 1000, run });
}

// The last of these hours of the day ("22:00") that has come, in ms: what is read once for each asks which one that is
// (NaN when one of them is no hour)
function came(hours, now = new Date()) {
  const at = (t, back) => { const [h, m] = String(t).split(':').map(Number); return new Date(now.getFullYear(), now.getMonth(), now.getDate() - back, h, m).getTime(); };
  return Math.max(...hours.flatMap((t) => [at(t, 0), at(t, 1)]).filter((t) => !(t > now)));
}

module.exports = { every, came };
