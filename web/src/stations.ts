export interface Track {
  id: string // YouTube video, from the artist, label or drama's own channel
  title: string
  by: string
}

export interface Station {
  name: string
  note: string
  tracks: Track[]
}

export const STATIONS: Station[] = [
  {
    name: 'Orange Caramel',
    note: 'Em coreano, só pela diversão',
    tracks: [
      { id: 'Med2XipHJJM', title: 'Catallena', by: 'Orange Caramel' },
      { id: 'VTDw-VWYpVg', title: 'Shanghai Romance', by: 'Orange Caramel' },
      { id: 'M-d8EYwmdWA', title: 'Lipstick', by: 'Orange Caramel' },
      { id: 'EnOp_t0kqeI', title: 'My Copycat', by: 'Orange Caramel' },
    ],
  },
  {
    name: 'Pop e R&B chinês',
    note: 'Em mandarim',
    tracks: [
      { id: 'DYptgVvkVLQ', title: '晴天', by: '周杰伦 Jay Chou' },
      { id: 'kBnePbLl9lw', title: '有点甜', by: '汪苏泷 Silence Wang e By2' },
      { id: 'bu7nU9Mhpyo', title: '告白气球', by: '周杰伦 Jay Chou' },
      { id: 'XsWsKb-3pSU', title: '万有引力', by: '汪苏泷 Silence Wang' },
      { id: 'Bbp9ZaJD_eA', title: '七里香', by: '周杰伦 Jay Chou' },
      { id: 'k29ogXpdrYU', title: '不分手的恋爱', by: '汪苏泷 Silence Wang' },
      { id: '6Q0Pd53mojY', title: '夜曲', by: '周杰伦 Jay Chou' },
      { id: 'LWV-f6dMN3Q', title: '修炼爱情', by: '林俊杰 JJ Lin' },
      { id: 'wuwbok3wlGE', title: '不得不爱', by: '潘玮柏 Will Pan' },
    ],
  },
  {
    name: 'Trilhas de C-drama',
    note: 'Em mandarim',
    tracks: [
      { id: 'BYP8D4Lcqok', title: '一笑倾城', by: 'Love O2O' },
      { id: 'qw9qJNzySbo', title: '只想把你偷偷藏好', by: 'Hidden Love' },
      { id: 'cJ0GPbSlpQA', title: '像晴天像雨天', by: 'The First Frost' },
      { id: '7I1SPKwTXJ0', title: '我多喜欢你，你会知道', by: 'A Love So Beautiful' },
      { id: 'nWeYKvW_ToI', title: '第一默契', by: 'Falling Into Your Smile' },
      { id: '5TZmZ8h0QU4', title: '烟火星辰', by: 'You Are My Glory' },
      { id: '3dJpTH08V7U', title: '无名之辈', by: 'Go Go Squid' },
    ],
  },
]
