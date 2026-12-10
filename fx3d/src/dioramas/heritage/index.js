// Every heritage template, in the order `all` renders them.
import { fatehpursikri, humayun, qutub, redfort, taj } from './mughal.js';
import { amer, hawamahal, jaisalmer, jalmahal, mehrangarh, udaipur, umaidbhawan } from './rajasthan.js';
import { charminar, gateway, hampi, meenakshi, mysore, thanjavur } from './south.js';
import { goldentemple, khajuraho, konark, ranikivav, sanchi, victoria } from './east.js';

export const HERITAGE = {
  taj, redfort, qutub, humayun, fatehpursikri,
  hawamahal, amer, udaipur, mehrangarh, jaisalmer, jalmahal, umaidbhawan,
  gateway, charminar, mysore, meenakshi, thanjavur, hampi,
  victoria, goldentemple, konark, khajuraho, sanchi, ranikivav,
};
