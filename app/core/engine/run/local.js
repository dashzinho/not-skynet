// The local layer, in one place for the rest of the app (J.L): everything Assistant does without a model round trip.
// Each part lives with the ability it belongs to; this file only gathers them.
//   ears/hearing.js     mishearings fixed, his own voice taken out of a recording, words learnt from corrections
//   voice/phrasing.js   varied acknowledgements, pacing, spoken times and dates, short spoken answers
//   screen/status.js    the status line and orb icon for the tool running now
//   mind/intents.js     quiet mode, his instant commands, instant PC actions, the display by voice
//   features/reminders/nudger.js   presence, proactive nudges (deadlines, reminders, abilities') and the launch self-check
'use strict';
module.exports = {
  ...require('../../../features/ears/hearing'),
  ...require('../../../features/voice/phrasing'),
  ...require('../../../features/screen/status'),
  ...require('../../mind/intents'),
  ...require('../../../features/reminders/nudger'),
};
