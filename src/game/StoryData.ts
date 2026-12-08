import { StoryLine } from './types';

export interface StoryScript {
  id: string;
  chapter: string;
  lines: StoryLine[];
}

export const STORY_SCRIPTS: Record<string, StoryScript> = {
  // ===== 序幕：醒在 1983 年陈家暖炕头 =====
  intro_rebirth: {
    id: 'intro_rebirth',
    chapter: '序幕 · 重生 1983 腊月炕头',
    lines: [
      {
        speaker: '陈大山',
        roleTag: '陈家土坯房内',
        useHunterPortrait: true,
        text: '煤油灯的火苗晃了晃，土灶里松木噼啪作响……我竟然真重生回了 1983 年腊月的靠山屯家里！',
      },
      {
        speaker: '陈大山',
        roleTag: '前世悔恨',
        useHunterPortrait: true,
        text: '前世我浑浑噩噩、赌输了家底，就在今晚没凑够退烧药钱，害得闺女小花落下病根、秀兰操碎了心……老天既让我重活一遭，这一步一步我绝不再走错！',
      },
      {
        speaker: '媳妇秀兰',
        roleTag: '炕边焦急呼唤',
        text: '大山，你醒了？快到炕边来看看小花，额头烫得吓人……',
      },
    ],
  },

  // ===== 第 1 步：炕边与媳妇秀兰细聊病情 =====
  step1_wife_bedside: {
    id: 'step1_wife_bedside',
    chapter: '第一章 · 炕头探病',
    lines: [
      {
        speaker: '媳妇秀兰',
        roleTag: '陈家屋里 · 炕边',
        text: '小花从晌午烧到现在，三十九度多了！湿毛巾敷了一遍又一遍还是不退烧。听说供销社刚到了一批省城特效退烧西药……',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手',
        useHunterPortrait: true,
        text: '秀兰别慌，咱家现在手头还有多少钱？',
      },
      {
        speaker: '媳妇秀兰',
        roleTag: '陈家屋里 · 炕边',
        text: '我翻遍炕席底下就攒了这十二块大团结，灶膛里还煨了两块烤红薯给你路上垫肚子。东墙枪架上你爹留下的单管土铳我也擦干净了……',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手',
        useHunterPortrait: true,
        text: '行！我先去东墙枪架把猎枪和子弹带上，再推门去对面【国营供销社】问清楚药价和山货行情，今晚一定把药买回家！',
      },
    ],
  },

  // ===== 第 2 步：墙边取祖传猎枪 =====
  step2_take_gun: {
    id: 'step2_take_gun',
    chapter: '第一章 · 扛枪出门',
    lines: [
      {
        speaker: '陈大山',
        roleTag: '陈家屋里 · 木枪架',
        useHunterPortrait: true,
        text: '沉甸甸的熟铁枪管，18 发土制霰弹……前世我把这杆好枪压箱底吃灰，这辈子就靠它给娘俩打出一片天！',
      },
      {
        speaker: '媳妇秀兰',
        roleTag: '陈家屋里',
        text: '大山，门外风大雪厚，先去大路东头【国营供销社】进屋找王师傅打听退烧药价钱吧！大黑在院门口等你呢。',
      },
    ],
  },

  // ===== 第 3 步：走进供销社柜台问药价与行情 =====
  step3_coop_inquire: {
    id: 'step3_coop_inquire',
    chapter: '第一章 · 供销社问药',
    lines: [
      {
        speaker: '售货员老王',
        roleTag: '靠山屯国营供销社 · 柜台',
        text: '哟，陈家大山？今天太阳打西边出来了，手里还挎着猎枪！要买点啥？',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手',
        useHunterPortrait: true,
        text: '王叔，我家小花烧得厉害，听说社里来了特效退烧西药，多少钱一盒？',
      },
      {
        speaker: '售货员老王',
        roleTag: '靠山屯国营供销社 · 柜台',
        text: '省城调拨的紧俏药，一盒二十五块大团结！我看你手里才十二块吧？别急，社里正奉命收购山货——一只肥雪兔给十八块，七彩野鸡给二十四块！',
      },
      {
        speaker: '售货员老王',
        roleTag: '靠山屯国营供销社 · 柜台',
        text: '咱靠山屯村里可打不着野味，你得顺村中大路往北**过冰河木桥进山**！桥北西坡那片【北山白桦林】今早刚见雪兔和野鸡出没，打两只回来就够买药还剩富余！',
      },
    ],
  },

  // ===== 第 4 步：首次踏上冰河拱形木桥进山 =====
  step4_cross_bridge: {
    id: 'step4_cross_bridge',
    chapter: '第二章 · 过桥进山',
    lines: [
      {
        speaker: '陈大山',
        roleTag: '冰河跨河拱形木桥',
        useHunterPortrait: true,
        text: '过了这座冰河木桥，前面就是茫茫大兴安岭北山林海了！大黑耳朵竖起来了——西北坡【白桦林猎场】里有动静！',
      },
      {
        speaker: '陈大山',
        roleTag: '狩猎要诀',
        useHunterPortrait: true,
        text: '按 [C] 蹲伏潜行能压低脚步声不易惊跑猎物；按住右键或 [V] 开启光学瞄准镜、[Shift] 屏息稳枪，一枪放倒雪兔或野鸡！',
      },
    ],
  },

  // ===== 第 6 步：回陈家屋里给小花喂药退烧 =====
  act1_cured: {
    id: 'act1_cured',
    chapter: '第二章完 · 闺女退烧',
    lines: [
      {
        speaker: '媳妇秀兰',
        roleTag: '陈家屋里 · 炕边',
        text: '太好了大山！退烧西药刚喂下去半个钟头，小花额头凉下来、呼吸也匀称了，终于睡踏实了……',
      },
      {
        speaker: '媳妇秀兰',
        roleTag: '陈家屋里 · 炕边',
        text: '灶上炖着热乎酸菜肉汤，你快暖暖身子。你今天进山打猎那股稳当劲儿，真像变了个人！',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手',
        useHunterPortrait: true,
        text: '往后绝不让你们娘俩受穷！光打兔子野鸡只够温饱，我前世记得深山老林里藏着一窝价值连城的宝贝——先去屯西【老猎户张大爷木屋】进屋讨教下深山规矩！',
      },
    ],
  },

  // ===== 第 7 步：进老猎户张大爷木屋拜师学艺 =====
  act2_elder: {
    id: 'act2_elder',
    chapter: '第三章 · 木屋访老猎户',
    lines: [
      {
        speaker: '老猎户张大爷',
        roleTag: '屯西木刻楞木屋 · 火炉旁',
        text: '外头冻得慌，快坐火炉边烤烤！听说你小子昨儿过木桥进白桦林打着货给闺女救了急，好样儿的，有你爹当年的影子！',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手',
        useHunterPortrait: true,
        text: '张大爷，我这次登门是想进深山干票大的！我听说过冰河往东北冰瀑山坳走，一棵遮天蔽日的【百年古松】底下，今年冒了五品叶的百年老山参！',
      },
      {
        speaker: '老猎户张大爷',
        roleTag: '屯西木刻楞木屋 · 火炉旁',
        text: '好家伙，你小子哪来的通天眼力！那处东山老参谷我守了三十年才摸清山道！途中要是冷了，半山路边有座【半山护林歇脚木屋】能推门进去烤火看山图。',
      },
      {
        speaker: '老猎户张大爷',
        roleTag: '屯西木刻楞木屋 · 火炉旁',
        text: '来，桌上这 15 发好猎弹拿去防身！切记：挖到老山参千万别在供销社贱卖，去东郊森林小火车站台找【黑市老刘】出手！',
      },
    ],
  },

  // ===== 第 8 步：林铁黑市交锋 =====
  act3_blackmarket: {
    id: 'act3_blackmarket',
    chapter: '第四章 · 林铁黑市交锋',
    lines: [
      {
        speaker: '黑市老刘',
        roleTag: '东郊森林小火车货栈',
        text: '啧啧，品相还凑合……小兄弟，靠山屯这破地方没人认货，哥照顾你，这根山参给你八十块大团结，痛快点成交！',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手 · 前世记忆闪现',
        useHunterPortrait: true,
        text: '（前世 83 年腊月省城国营药材公司急缺五品老山参，收购价已经飙到 ¥240 以上！老刘这老狐狸想净赚我三倍差价！）',
        choices: [
          {
            id: 'bm_expose',
            label: '【凭前世记忆拆穿底价】要价 ¥220 + 拖拉机钥匙',
            sub: '“省城药材公司正按 ¥240 抢货，少一分我直接上林铁专列卖！”',
            style: 'primary',
          },
          {
            id: 'bm_safe',
            label: '【见好就收】¥150 现结 + 拖拉机钥匙',
            sub: '“给够一百五现款，再帮我把供销社那台拖拉机过户单办了！”',
            style: 'secondary',
          },
        ],
      },
    ],
  },

  act3_after_expose: {
    id: 'act3_after_expose',
    chapter: '第四章完 · 喜提东方红',
    lines: [
      {
        speaker: '黑市老刘',
        roleTag: '林铁货栈倒爷',
        text: '哎哟我的老弟，你连省城药材公司的内部牌价都摸得门清！哥服了！两百二大团结现数给你，供销社门口那台【东方红手扶拖拉机】钥匙也归你！',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手',
        useHunterPortrait: true,
        text: '痛快！不过钱财不露白……刚听站台脚夫说，村霸赵老三听说我发财了，正带人在屯北伐木场堵路呢，哼，正好开上拖拉机拿他立立威！',
      },
    ],
  },

  act3_after_safe: {
    id: 'act3_after_safe',
    chapter: '第四章完 · 喜提东方红',
    lines: [
      {
        speaker: '黑市老刘',
        roleTag: '林铁货栈倒爷',
        text: '哈哈，小兄弟敞亮！一百五大团结拿好，供销社门口那台【东方红手扶拖拉机】的钥匙我也给你配齐了——顺便提个醒，屯北赵老三正眼红盯着你呢！',
      },
    ],
  },

  // ===== 第 9 步：伐木场硬刚村霸赵老三 =====
  act4_bully_confront: {
    id: 'act4_bully_confront',
    chapter: '第五章 · 伐木场硬刚村霸',
    lines: [
      {
        speaker: '村霸赵老三',
        roleTag: '屯北红砖大院与伐木场',
        text: '站住！陈大山你个以前的穷光蛋，挖了老山参买了手扶拖拉机，不先孝敬哥几个一百块，今天别想竖着走出这片伐木场！',
      },
      {
        speaker: '陈大山',
        roleTag: '重生猎手',
        useHunterPortrait: true,
        text: '赵老三，前世你趁我家穷抢粮占宅基地，这笔账老子还没找你算，你倒自己送上门来了！',
        choices: [
          {
            id: 'bully_intimidate',
            label: '【朝天鸣枪震慑】先崩碎他们狗胆再收拾！',
            sub: '震慑削弱赵老三一伙一半士气血量，打跑后多索赔 ¥30',
            style: 'primary',
          },
          {
            id: 'bully_fight',
            label: '【放狗硬刚】“大黑，咬死这帮王八蛋！”',
            sub: '大黑直接扑咬村霸，端枪正面干翻全员！',
            style: 'secondary',
          },
        ],
      },
    ],
  },

  act4_cleared: {
    id: 'act4_cleared',
    chapter: '第五章完 · 全屯立威',
    lines: [
      {
        speaker: '村霸赵老三',
        roleTag: '抱头鼠窜',
        text: '大山哥饶命！大山爷饶命！赔款给您放地上了，以后全靠山屯我赵老三见了您绕道走！',
      },
      {
        speaker: '老猎户张大爷',
        roleTag: '护林急报',
        text: '大山干得漂亮！正好有件大事非你不可——最北边【黑风岭护林瞭望塔】下面来了头三百多斤的【黑风野猪王】，拱毁了庄稼还伤了护林员，先回供销社换双管枪或五六半，再开拖拉机上山除了这祸害吧！',
      },
    ],
  },

  // ===== 第 10 步：击杀黑风野猪王 =====
  act5_boar_king_slain: {
    id: 'act5_boar_king_slain',
    chapter: '第六章 · 雪原猎王',
    lines: [
      {
        speaker: '陈大山',
        roleTag: '靠山屯猎王',
        useHunterPortrait: true,
        text: '呼……三百多斤的黑风野猪王总算伏诛了！赶紧把野猪王拾起来装上拖拉机车斗，拉回【国营供销社】室内柜台卖个满堂彩，置办全套建材翻盖【红砖大瓦房】！',
      },
    ],
  },

  // ===== 第 11 步：大结局 · 红砖大瓦房落成 =====
  act6_victory: {
    id: 'act6_victory',
    chapter: '大结局 · 红砖大瓦房落成',
    lines: [
      {
        speaker: '媳妇秀兰',
        roleTag: '陈氏红砖大瓦房',
        text: '大山，你看咱家这敞亮的新红砖大瓦房、大红灯笼，全靠山屯头一份气派！乡亲们都夸你是咱们大兴安岭第一猎王，小花刚才还在热炕头活蹦乱跳地笑呢！',
      },
      {
        speaker: '陈大山',
        roleTag: '1983 靠山屯猎王',
        useHunterPortrait: true,
        text: '这只是 1983 年的开头！往后的好日子长着呢——屋里暖炕永远留着热饭，林海雪原那么大，咱随时还能推门发动东方红拖拉机，带着大黑继续闯荡！',
      },
    ],
  },
};
