import type { ReactNode } from 'react'
import type { Mood, Place, Sky, Weather } from './scene'

interface Look {
  hair: 'short' | 'bob' | 'bun'
  hairColor: string
  top: string
  skin: string
  glasses?: boolean
  coat?: boolean
}

const LOOKS: Record<string, Look> = {
  小明: { hair: 'short', hairColor: '#23262f', top: '#2f7fb8', skin: '#f3c9a3' },
  小红: { hair: 'bob', hairColor: '#2b1d24', top: '#d9483b', skin: '#f6d2b0' },
  老师: { hair: 'bun', hairColor: '#3a2a25', top: '#4d7c5b', skin: '#eec39c', glasses: true },
  医生: { hair: 'short', hairColor: '#33302e', top: '#6aa7b0', skin: '#eec39c', coat: true },
  服务员: { hair: 'bob', hairColor: '#3a2622', top: '#8c3b52', skin: '#f3c9a3' },
  妈妈: { hair: 'bob', hairColor: '#4a2f28', top: '#c77a2c', skin: '#f3c9a3' },
  爸爸: { hair: 'short', hairColor: '#2e2a2a', top: '#55606e', skin: '#e9bb92', glasses: true },
  奶奶: { hair: 'bun', hairColor: '#c9c7c4', top: '#7d5a86', skin: '#eec7a6', glasses: true },
  爷爷: { hair: 'short', hairColor: '#d2d0cc', top: '#6f6a4e', skin: '#eac09b' },
  先生: { hair: 'short', hairColor: '#4b3a30', top: '#3d4f6b', skin: '#eac09b' },
  女士: { hair: 'bun', hairColor: '#5b3a2c', top: '#a8506c', skin: '#f3c9a3' },
  姐姐: { hair: 'bob', hairColor: '#33222a', top: '#3f8f8a', skin: '#f6d2b0' },
  妹妹: { hair: 'bun', hairColor: '#2b1d24', top: '#e08a9b', skin: '#f6d2b0' },
}
const OTHER: Look = { hair: 'short', hairColor: '#3b2f2c', top: '#8a6bb0', skin: '#f0c6a0' }

const MOUTHS: Record<Mood, string> = {
  calm: 'M89 143 Q100 149 111 143',
  happy: 'M84 139 Q100 159 116 139',
  sad: 'M89 149 Q100 141 111 149',
}

function Person({ name, mood, talking }: { name: string; mood: Mood; talking: boolean }) {
  const { hair, hairColor, top, skin, glasses, coat } = LOOKS[name] ?? OTHER
  return (
    <svg viewBox="0 0 200 300">
      {hair === 'bob' && (
        <path fill={hairColor} d="M36 118C30 46 70 30 100 30s70 16 64 88l4 52q-68 22-136 0z" />
      )}
      {hair === 'bun' && <circle cx="100" cy="30" r="24" fill={hairColor} />}
      {/* The body goes on below the frame, so it never ends in mid-air. */}
      <path fill={top} d="M12 300c0-78 42-104 88-104s88 26 88 104v600H12z" />
      {coat && <path fill="#f4f6f5" d="M12 300c0-72 36-100 66-103l22 60 22-60c30 3 66 31 66 103h-70l-18-30-18 30z" />}
      <path fill={skin} d="M84 160h32v36q-16 18-32 0z" />
      <ellipse cx="100" cy="114" rx="52" ry="58" fill={skin} />
      {hair === 'bob' ? (
        <path fill={hairColor} d="M46 112C44 62 72 46 100 46s56 16 54 66c-8-18-16-26-24-30-20 8-46 8-60 0-10 6-18 16-24 30z" />
      ) : (
        <path fill={hairColor} d="M45 112C36 54 70 36 102 38c34-2 62 20 53 74-5-20-13-30-25-36-22 12-46 12-64 4-11 8-17 18-21 32z" />
      )}
      <g className="eyes" fill="#22201f">
        <circle cx="81" cy="119" r="5" />
        <circle cx="119" cy="119" r="5" />
      </g>
      {glasses && (
        <g fill="none" stroke="#33302e" strokeWidth="3">
          <circle cx="81" cy="119" r="14" />
          <circle cx="119" cy="119" r="14" />
          <path d="M95 118h10" />
        </g>
      )}
      <g fill="#e2806b" opacity=".35">
        <circle cx="68" cy="135" r="8" />
        <circle cx="132" cy="135" r="8" />
      </g>
      {talking ? (
        <ellipse className="talking" cx="100" cy="145" rx="9" ry="7" fill="#7d2f2b" />
      ) : (
        <path d={MOUTHS[mood]} fill="none" stroke="#7d2f2b" strokeWidth="4" strokeLinecap="round" />
      )}
    </svg>
  )
}

function Animal({ dog }: { dog: boolean }) {
  const fur = dog ? '#c58b52' : '#e39a45'
  const dark = dog ? '#8a5a31' : '#b96d22'
  return (
    <svg viewBox="0 0 160 170">
      <path className="tail" d="M118 150q38-6 26-52" fill="none" stroke={dark} strokeWidth="13" strokeLinecap="round" />
      <path fill={fur} d="M38 168c-6-52 12-78 42-78s48 26 42 78z" />
      <ellipse cx="80" cy="144" rx="20" ry="24" fill="#fbe9d2" />
      {dog ? (
        <path fill={dark} d="M36 34q-20 6-14 48 14 4 22-22zM124 34q20 6 14 48-14 4-22-22z" />
      ) : (
        <path fill={fur} d="M38 52L36 10l32 22zM122 52l2-42-32 22z" />
      )}
      <ellipse cx="80" cy="62" rx="46" ry="38" fill={fur} />
      {!dog && <path d="M72 26v14M80 24v16M88 26v14" stroke={dark} strokeWidth="5" strokeLinecap="round" />}
      <g className="eyes" fill="#22201f">
        <circle cx="63" cy="60" r="5.5" />
        <circle cx="97" cy="60" r="5.5" />
      </g>
      <ellipse cx="80" cy="78" rx="19" ry="13" fill="#fbe9d2" />
      <path d="M75 72h10l-5 6z" fill="#22201f" />
      <path d="M80 78q-6 9-13 4M80 78q6 9 13 4" fill="none" stroke="#22201f" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  )
}

const DAY = { sky: '#f6c98d', sun: '#fff1cf', far: '#e79a6a', mid: '#b9615a', near: '#6e3b52', ground: '#46293f', wall: '#f0d9b5', trim: '#c9825a', dark: '#7a4436', light: '#fff4dc' }
const NIGHT = { sky: '#1d2b53', sun: '#f7ecc4', far: '#2c4070', mid: '#27355f', near: '#1a2446', ground: '#121a35', wall: '#35466f', trim: '#4f6393', dark: '#1b2547', light: '#ffd98a' }
type Paint = typeof DAY

// Everything is cut paper: flat shapes in layers, each with its own shadow.
const Layer = ({ children }: { children: ReactNode }) => <g className="paper">{children}</g>

function Outside({ c }: { c: Paint }) {
  return (
    <>
      <circle cx="930" cy="170" r="70" fill={c.sun} />
      <Layer><path fill={c.far} d="M0 420q180-170 360-60t380-60 460 70v400H0z" /></Layer>
      <Layer><path fill={c.mid} d="M0 500q240-110 480-20t720-60v350H0z" /></Layer>
    </>
  )
}

function Room({ c, floor }: { c: Paint; floor: string }) {
  return (
    <>
      <path fill={c.wall} d="M0 0h1200v700H0z" />
      <Layer><path fill={floor} d="M0 500h1200v200H0z" /></Layer>
    </>
  )
}

function Window({ c, x, y = 110, w = 220, h = 230 }: { c: Paint; x: number; y?: number; w?: number; h?: number }) {
  return (
    <Layer>
      <rect x={x - 14} y={y - 14} width={w + 28} height={h + 28} fill={c.trim} />
      <rect x={x} y={y} width={w} height={h} fill={c.sky} />
      <circle cx={x + w * 0.7} cy={y + h * 0.3} r="24" fill={c.sun} />
      <path d={`M${x} ${y + h * 0.75}q${w / 4}-60 ${w / 2}-10t${w / 2}-10V${y + h}H${x}z`} fill={c.far} />
      <path d={`M${x + w / 2} ${y}v${h}M${x} ${y + h / 2}h${w}`} stroke={c.trim} strokeWidth="10" />
    </Layer>
  )
}

const Lantern = ({ x, y }: { x: number; y: number }) => (
  <Layer>
    <path d={`M${x} 0V${y}`} stroke="#5a2a2a" strokeWidth="4" />
    <ellipse cx={x} cy={y + 38} rx="46" ry="38" fill="#d9342b" />
    <path d={`M${x - 20} ${y}h40M${x - 20} ${y + 76}h40`} stroke="#f0b13e" strokeWidth="9" />
    <path d={`M${x} ${y + 80}v36`} stroke="#f0b13e" strokeWidth="5" />
  </Layer>
)

const SETS: Record<Place, (c: Paint) => ReactNode> = {
  street: (c) => (
    <>
      <Outside c={c} />
      <Layer>
        <path fill={c.near} d="M60 660V400l-40 6q90-30 130-86 40 56 130 86l-40-6v260zM820 660V350l-50 8q110-40 160-110 50 70 160 110l-50-8v310z" />
        <path fill={c.light} d="M120 470h50v60h-50zM880 430h50v60h-50zM970 430h50v60h-50z" />
      </Layer>
      <Layer><path fill={c.ground} d="M0 610q600-50 1200 0v90H0z" /></Layer>
    </>
  ),
  school: (c) => (
    <>
      <Room c={c} floor={c.dark} />
      <Layer>
        <rect x="330" y="90" width="540" height="270" fill={c.trim} />
        <rect x="348" y="108" width="504" height="234" fill="#2f5d4e" />
        <text x="600" y="250" textAnchor="middle" fontSize="90" fill="#e8f0e6" className="chalk">你好</text>
      </Layer>
      <Window c={c} x={60} w={190} />
      <Window c={c} x={950} w={190} />
      <Layer><path fill={c.trim} d="M80 540h260v24H80zM100 564h18v136h-18zM302 564h18v136h-18zM860 540h260v24H860zM880 564h18v136h-18zM1082 564h18v136h-18z" /></Layer>
    </>
  ),
  home: (c) => (
    <>
      <Room c={c} floor={c.dark} />
      <Window c={c} x={150} w={260} />
      <Layer>
        <rect x="860" y="150" width="200" height="420" fill={c.trim} />
        <rect x="880" y="170" width="160" height="400" fill={c.near} />
        <circle cx="1014" cy="380" r="9" fill="#f0b13e" />
      </Layer>
      <Layer>
        <path d="M640 0v90" stroke={c.dark} strokeWidth="5" />
        <path fill="#f0b13e" d="M580 150q10-62 60-62t60 62z" />
      </Layer>
      <Layer><path fill={c.trim} d="M450 520q0-70 60-70h200q60 0 60 70v80H450z" /></Layer>
    </>
  ),
  station: (c) => (
    <>
      <Outside c={c} />
      <Layer>
        <path fill="#e9eef0" d="M-20 300h1010q170 20 220 190v80H-20z" />
        <path fill="#c8433a" d="M-20 470h1215q12 24 14 44H-20z" />
        <path fill={c.dark} d="M40 345h130v84H40zM210 345h130v84H210zM380 345h130v84H380zM550 345h130v84H550zM720 345h130v84H720zM900 345h80q70 14 100 84H900z" />
        <path fill={c.light} opacity=".8" d="M52 357h106v60H52zM392 357h106v60H392zM732 357h106v60H732z" />
      </Layer>
      <Layer><path fill={c.ground} d="M0 580h1200v120H0z" /><path stroke="#f0b13e" strokeWidth="8" d="M0 600h1200" /></Layer>
    </>
  ),
  shop: (c) => (
    <>
      <Room c={c} floor={c.dark} />
      <Layer>
        <path fill={c.trim} d="M80 130h1040v18H80zM80 270h1040v18H80zM80 410h1040v18H80z" />
        {[0, 1, 2].map((row) =>
          Array.from({ length: 14 }, (_, i) => (
            <rect key={`${row}${i}`} x={100 + i * 73} y={130 + row * 140 - 50 - ((i * 7 + row * 5) % 4) * 9} width={44} height={50 + ((i * 7 + row * 5) % 4) * 9} rx={i % 3 === 0 ? 20 : 4} fill={['#d9483b', '#f0b13e', '#3f8f8a', '#7d5a86', '#e9eef0'][(i + row * 2) % 5]} />
          )),
        )}
      </Layer>
      <Lantern x={90} y={20} />
      <Lantern x={1110} y={20} />
    </>
  ),
  restaurant: (c) => (
    <>
      <Room c={c} floor={c.dark} />
      <Window c={c} x={470} w={260} h={200} />
      <Lantern x={200} y={70} />
      <Lantern x={370} y={30} />
      <Lantern x={830} y={30} />
      <Lantern x={1000} y={70} />
      <Layer>
        <path fill={c.trim} d="M120 530h960v34H120zM180 564h26v136h-26zM994 564h26v136h-26z" />
        <path fill="#e9eef0" d="M250 500h110q-8 32-55 32t-55-32zM840 500h110q-8 32-55 32t-55-32z" />
      </Layer>
    </>
  ),
  hospital: (c) => (
    <>
      <Room c={{ ...c, wall: c === NIGHT ? '#3b5674' : '#dcebe6' }} floor={c === NIGHT ? '#24384f' : '#9dbfb6'} />
      <Window c={{ ...c, trim: '#f4f6f5' }} x={120} w={240} />
      <Layer><path fill="#d9483b" d="M930 120h50v50h50v50h-50v50h-50v-50h-50v-50h50z" /></Layer>
      <Layer><path fill="#f4f6f5" d="M420 470h360q30 0 30 40v60H420z" /><path fill="#6aa7b0" d="M520 480h290v60H520z" /></Layer>
    </>
  ),
}

interface Props {
  place: Place
  sky: Sky
  weather: Weather
  cast: string[]
  speaker?: string
  mood?: Mood
  talking?: boolean
}

export function Stage({ place, sky, weather, cast, speaker, mood = 'calm', talking = false }: Props) {
  return (
    <div className="stage" aria-hidden="true">
      <svg key={`${place}${sky}`} className="set" viewBox="0 0 1200 700" preserveAspectRatio="xMidYMax slice">
        <rect width="1200" height="700" fill={(sky === 'night' ? NIGHT : DAY).sky} />
        {SETS[place](sky === 'night' ? NIGHT : DAY)}
      </svg>
      {weather !== 'clear' && <div className={`weather ${weather}`} />}
      <div className="cast">
        {cast.map((name) => {
          const animal = name === '猫' || name === '狗'
          const quiet = speaker !== undefined && speaker !== name
          return (
            <div key={name} className={`actor ${animal ? 'animal' : ''} ${quiet ? 'quiet' : speaker ? 'speaking' : ''}`}>
              {animal ? (
                <Animal dog={name === '狗'} />
              ) : (
                <Person name={name} mood={quiet ? 'calm' : mood} talking={talking && speaker === name} />
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
