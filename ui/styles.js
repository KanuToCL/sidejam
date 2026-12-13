'use strict';
// Each style has two musical directions. Only mix in textures from its own bank.
const styleBanks = [
  {
    name:'Synths & electro',
    textures:['tape flutter','wide analog pads','glassy arpeggios','slow filter sweeps'],
    styles:[
      ['Dark synthwave','pulsing octave bass, gated snare','detuned saw bass, tom fills'],
      ['Italo disco','bouncing bass, sparkling keys','robotic claps, octave jumps'],
      ['French electro','chopped disco chords, pumping kick','elastic bass, crunchy claps'],
      ['Cold wave','chorus bass, stark machine drums','icy lead, straight eighth notes'],
      ['Space disco','laser stabs, galloping synths','cosmic strings, syncopated hats'],
      ['Dreamwave','soft kick, drifting chords','bell melody, slow bass swells'],
      ['Electro boogie','snappy drum machine, synth brass','rubbery bass, hard handclaps'],
      ['Industrial EBM','metallic hits, marching kick','grinding bass, clipped snares']
    ]
  },
  {
    name:'House & techno',
    textures:['distant echoes','warm saturation','a long breakdown','subtle filter motion'],
    styles:[
      ['Minimal dub techno','muted chord stabs, deep sub','soft kick, ghostly offbeats'],
      ['Chicago house','piano riffs, swinging hats','organ bass, jackin claps'],
      ['Detroit techno','soulful pads, driving kick','metallic hats, rolling chords'],
      ['Acid house','squelchy bass, dry rimshots','resonant slides, sharp claps'],
      ['Deep house','velvet keys, soft shuffle','rounded bass, ticking hats'],
      ['Melodic techno','minor arpeggios, heavy pulse','long synth bends, tight kicks'],
      ['Gospel house','piano stabs, offbeat claps','organ swells, bright tambourine'],
      ['Progressive trance','rolling bass, soaring lead','plucked chords, rising pulses']
    ]
  },
  {
    name:'Breaks & bass',
    textures:['dub echoes','airy synth washes','a dark club mix','sudden dropouts'],
    styles:[
      ['UK garage','skipping two-step, organ chops','shuffled hats, bass replies'],
      ['Liquid drum and bass','rolling breaks, soft piano','flowing sub, bright strings'],
      ['Jungle','chopped breaks, deep subs','rapid snare cuts, ragga stabs'],
      ['Neurofunk','growling bass, razor snares','sliding Reese bass, hard breaks'],
      ['Half-time dubstep','wobbling sub, cavernous snare','sparse kicks, metallic bass'],
      ['Big beat','fuzz bass, huge sampled drums','funk breaks, chopped guitars'],
      ['Footwork','triplet kicks, frantic claps','stuttering toms, sub drops'],
      ['Broken beat','loose kicks, jazz chords','offbeat bass, shifting accents']
    ]
  },
  {
    name:'Hip-hop & beats',
    textures:['vinyl crackle','tape wobble','muted highs','dusty samples'],
    styles:[
      ['Dusty lo-fi hip hop','lazy swing, mellow piano','lazy snare, soft guitar chops'],
      ['Trip-hop noir','slow breakbeat, sinister bass','detuned piano, heavy downbeats'],
      ['Boom bap','punchy snare, jazz loop','chunky kick, chopped horns'],
      ['G-funk','whistling lead, laid-back bass','claps, sliding synth lines'],
      ['Memphis phonk','cowbell riff, distorted 808','chopped bells, hard kicks'],
      ['Abstract hip-hop','stumbling drums, odd loops','bent chords, asymmetric breaks'],
      ['Cloud rap','floating chords, long subs','half-time clap, glass bells'],
      ['Jazz rap','upright bass, brushed drums','piano fragments, mellow horns']
    ]
  },
  {
    name:'Soul & jazz',
    textures:['tape warmth','a live room','soft brass replies','silky electric piano'],
    styles:[
      ['Warm jazz funk','syncopated bass, crisp snares','muted guitar, tight ghost notes'],
      ['Neo soul, pocket drums','lush ninth chords','lazy bass slides'],
      ['After-hours jazz','upright bass, quiet brushes','sparse piano, breathy sax'],
      ['Psychedelic soul','wah guitar, slow backbeat','swirling keys, fuzz bass'],
      ['Jazz fusion','restless bass, sharp accents','fast unison runs, ride cymbal'],
      ['New Orleans funk','second-line snare, fat bass','brass hits, syncopated kicks'],
      ['Boogie funk','slap bass, handclaps','clavinet riffs, crisp hi-hats'],
      ['Cool jazz','walking bass, muted trumpet','light swing, sparse comping']
    ]
  },
  {
    name:'Global grooves',
    textures:['warm room sound','close percussion','spacious phrasing','a sunlit live mix'],
    styles:[
      ['Acoustic bossa nova','nylon chords, soft shaker','gentle syncopation, round bass'],
      ['Afrobeat','interlocking guitars, congas','brass replies, restless bass'],
      ['Highlife','bright guitars, bell accents','lilting horns, airy bass runs'],
      ['Cumbia','accordion hooks, scraping guiro','bass bounce, playful clarinet'],
      ['Samba jazz','surdo pulse, lively piano','nimble bass, bright tamborim'],
      ['Roots reggae','one-drop drums, deep bass','offbeat organ, clipped guitar'],
      ['Amapiano','log drum, airy piano','shuffling hats, rolling bass'],
      ['Flamenco rumba','percussive strums, handclaps','cajon rhythm, nylon runs']
    ]
  },
  {
    name:'Guitars & bands',
    textures:['spring reverb','a raw live mix','tape compression','a wide stereo image'],
    styles:[
      ['Dream pop, shimmering guitars','soft toms, long chords','hazy bass, slow swells'],
      ['Desert psych','tremolo guitar, hypnotic bass','sinuous riff, hand drums'],
      ['Post-punk','angular guitars, driving bass','sparse chords, urgent toms'],
      ['Shoegaze','fuzz guitars, buried drums','pitch bends, heavy cymbals'],
      ['Surf rock','tremolo picking, fast snare','twangy lead, rolling toms'],
      ['Math rock','tapped guitar, shifting meter','clean riffs, stop-start drums'],
      ['Motorik rock','steady pulse, looping bass','hypnotic eighths, organ drone'],
      ['Southern blues','slide guitar, slow shuffle','gritty bends, walking bass']
    ]
  },
  {
    name:'Ambient & score',
    textures:['long silences','a distant hall','soft tape hiss','slow crescendos'],
    styles:[
      ['Ambient, slow evolving textures','soft drones','suspended chords'],
      ['Nordic folk','bowed strings, open fifths','fingerpicked guitar, foot taps'],
      ['Neo-classical','felt piano, low cello','string ostinato, piano echoes'],
      ['Sci-fi suspense','low synth pulse, ticking clock','detuned strings, metal scrapes'],
      ['Cinematic post-rock','guitar swells, slow toms','repeating piano, bowed guitar'],
      ['Dungeon synth','hollow flutes, minor chords','ancient bells, organ drones'],
      ['Minimal piano','repeating figures, soft pedal','broken chords, spare melody'],
      ['Underwater ambient','muffled bells, deep swells','slow pulses, drifting harmonics']
    ]
  }
];
