const { META, SECTIONS, ANSWERS, QUESTIONS } = window.WELL_CONTROL_DATA;

const SECTION_LABELS = {
  single: '单项选择题',
  multi: '多项选择题',
  judge: '判断题',
  fill: '填空题',
  short: '问答题',
  calc: '计算题',
};
const ICONS = { book: 'blue', drill: 'green', workover: 'orange' };
const STORAGE_KEY = 'well-control-quiz-progress';

const state = {
  tab: 'home',
  view: 'home',
  sectionId: null,
  chapterId: null,
  practice: {
    sectionIdx: 0,
    questionIdx: 0,
    selected: null,
    submitted: false,
    fillValues: [],
  },
};

const answerMap = Object.fromEntries(ANSWERS.chapters.map(c => [c.id, c]));
const questionMap = QUESTIONS ? Object.fromEntries(QUESTIONS.chapters.map(c => [c.id, c])) : {};

// 只展示有练习题的章节，不含参考答案
const PRACTICE_SECTIONS = SECTIONS.filter(s => s.id !== 'answers');

function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function getQuestion(chId, secIdx, qIdx) {
  return questionMap[chId]?.sections[secIdx]?.questions[qIdx] || null;
}

function getChapter(sectionId, chapterId) {
  const sec = SECTIONS.find(s => s.id === sectionId);
  return sec?.chapters.find(c => c.id === chapterId);
}

function loadProgress() {
  try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}'); }
  catch { return {}; }
}

function saveProgress(data) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
}

function totalQuestions() {
  let n = 0;
  for (const ch of ANSWERS.chapters) {
    for (const sec of ch.sections) n += sec.answers.length;
  }
  return n;
}

function getProgressStats() {
  const p = loadProgress();
  let done = 0, correct = 0;
  for (const v of Object.values(p)) {
    if (v.submitted) {
      done++;
      if (v.correct) correct++;
    }
  }
  return { done, correct, total: totalQuestions() };
}

function qKey(chId, secIdx, qIdx) {
  return `${chId}:${secIdx}:${qIdx}`;
}

function getChapterProgress(chId) {
  const ch = answerMap[chId];
  if (!ch) return { done: 0, total: 0 };
  const p = loadProgress();
  let done = 0, total = 0;
  ch.sections.forEach((sec, si) => {
    sec.answers.forEach((_, qi) => {
      total++;
      if (p[qKey(chId, si, qi)]?.submitted) done++;
    });
  });
  return { done, total };
}

function navigate(view, opts = {}) {
  state.view = view;
  Object.assign(state, opts);
  if (view === 'home') state.tab = 'home';
  else if (view === 'progress-view') state.tab = 'progress';
  else if (view === 'about-view') state.tab = 'about';
  else if (view === 'practice') state.tab = 'home';
  render();
}

function startPractice(sectionId, chapterId) {
  state.practice = { sectionIdx: 0, questionIdx: 0, selected: null, submitted: false, fillValues: [] };
  navigate('practice', { sectionId, chapterId });
}

function checkAnswer(section, answer, selected) {
  if (section.type === 'single' || section.type === 'multi') {
    const correct = String(answer).toUpperCase();
    const sel = String(selected).toUpperCase();
    return correct === sel || correct.split('').sort().join('') === sel.split('').sort().join('');
  }
  if (section.type === 'judge') return Boolean(answer) === Boolean(selected);
  if (section.type === 'fill') {
    if (!Array.isArray(answer) || !Array.isArray(selected)) return false;
    return answer.every((a, i) =>
      String(selected[i] || '').trim().replace(/\s+/g, '') === String(a).trim().replace(/\s+/g, '')
    );
  }
  return null;
}

function formatAnswer(section, answer) {
  if (section.type === 'judge') return answer ? '正确' : '错误';
  if (section.type === 'fill') return Array.isArray(answer) ? answer.join('、') : answer;
  return answer;
}

function renderNav() {
  document.querySelectorAll('.nav-link').forEach(el => {
    el.classList.toggle('active', el.dataset.tab === state.tab);
    el.onclick = () => {
      if (el.dataset.tab === 'home') navigate('home');
      else if (el.dataset.tab === 'progress') navigate('progress-view');
      else if (el.dataset.tab === 'about') navigate('about-view');
    };
  });
  document.getElementById('logoHome').onclick = (e) => {
    e.preventDefault();
    navigate('home');
  };
}

function renderHome() {
  const stats = getProgressStats();
  const pct = stats.total ? Math.round(stats.done / stats.total * 100) : 0;

  return `
    <div class="page-header">
      <h1>${META.title}</h1>
      <p>共 ${stats.total} 道练习题 · 文字版在线练习</p>
    </div>
    <div class="stats-row">
      <div class="stat-card"><div class="stat-num">${stats.total}</div><div class="stat-label">总题数</div></div>
      <div class="stat-card"><div class="stat-num">${stats.done}</div><div class="stat-label">已练习</div></div>
      <div class="stat-card"><div class="stat-num">${pct}%</div><div class="stat-label">完成度</div></div>
    </div>
    ${PRACTICE_SECTIONS.map(sec => `
      <div class="section-block">
        <div class="section-title">${sec.title}</div>
        <div class="chapter-grid">
          ${sec.chapters.filter(ch => answerMap[ch.id]).map(ch => {
            const pg = getChapterProgress(ch.id);
            const pctCh = pg.total ? Math.round(pg.done / pg.total * 100) : 0;
            return `
              <div class="chapter-card" data-section="${sec.id}" data-chapter="${ch.id}">
                <div class="chapter-icon ${ICONS[sec.icon] || 'blue'}">✎</div>
                <div class="chapter-body">
                  <h3>${ch.title}</h3>
                  <p>${pg.total} 道题${pg.done ? ` · 已完成 ${pctCh}%` : ''}</p>
                </div>
                ${pg.done ? `<span class="chapter-progress">${pg.done}/${pg.total}</span>` : ''}
              </div>`;
          }).join('')}
        </div>
      </div>
    `).join('')}
  `;
}

function renderPractice() {
  const ch = answerMap[state.chapterId];
  const chMeta = getChapter(state.sectionId, state.chapterId);
  if (!ch) return '<p>暂无练习题</p>';

  const secIdx = state.practice.sectionIdx;
  const qIdx = state.practice.questionIdx;
  const section = ch.sections[secIdx];
  const answer = section.answers[qIdx];
  const total = section.answers.length;
  const qData = getQuestion(state.chapterId, secIdx, qIdx);
  const saved = loadProgress()[qKey(state.chapterId, secIdx, qIdx)];

  let answerUI = '';
  const submitted = state.practice.submitted || saved?.submitted;
  const qText = qData?.text || `（第 ${qIdx + 1} 题）`;

  if (section.type === 'single' || section.type === 'multi') {
    const opts = qData?.options?.length ? qData.options : ['A. 选项A', 'B. 选项B', 'C. 选项C', 'D. 选项D'];
    const sel = state.practice.selected ?? saved?.selected;
    answerUI = `<div class="option-grid">${opts.map(opt => {
      const letter = opt.charAt(0);
      const label = opt.includes('.') ? opt.slice(2).trim() : opt;
      let cls = 'option-btn';
      if (sel === letter) cls += ' selected';
      if (submitted) {
        const correct = String(answer).toUpperCase();
        if (letter === correct || correct.includes(letter)) cls += ' correct';
        else if (sel === letter) cls += ' wrong';
      }
      return `<button class="${cls}" data-opt="${letter}"><span class="letter">${letter}</span><span>${esc(label)}</span></button>`;
    }).join('')}</div>`;
  } else if (section.type === 'judge') {
    const sel = state.practice.selected ?? saved?.selected;
    answerUI = `<div class="judge-row">
      <button class="judge-btn true-btn ${sel === true ? 'selected' : ''} ${submitted && answer === true ? 'correct' : ''} ${submitted && sel === true && answer !== true ? 'wrong' : ''}" data-judge="true">✓ 正确</button>
      <button class="judge-btn false-btn ${sel === false ? 'selected' : ''} ${submitted && answer === false ? 'correct' : ''} ${submitted && sel === false && answer !== false ? 'wrong' : ''}" data-judge="false">✕ 错误</button>
    </div>`;
  } else if (section.type === 'fill') {
    const blanks = Array.isArray(answer) ? answer.length : (qData?.blanks || 1);
    const vals = state.practice.fillValues.length ? state.practice.fillValues : (saved?.selected || Array(blanks).fill(''));
    answerUI = Array.from({ length: blanks }, (_, i) =>
      `<input class="fill-input" data-fill="${i}" placeholder="请填写第 ${i + 1} 空" value="${esc(vals[i] || '')}" ${submitted ? 'readonly' : ''}>`
    ).join('');
  } else {
    answerUI = `<p style="color:var(--text-secondary);font-size:14px">请思考后点击「查看答案」。</p>`;
  }

  const isCorrect = submitted ? (saved?.correct ?? checkAnswer(section, answer,
    section.type === 'fill' ? state.practice.fillValues : state.practice.selected)) : null;

  return `
    <div class="breadcrumb">
      <button id="backHome">章节列表</button>
      <span>/</span>
      <span>${esc(chMeta?.title || '')}</span>
    </div>

    <div class="practice-layout">
      <aside class="practice-sidebar">
        <div class="sidebar-title">题型</div>
        ${ch.sections.map((s, i) => `
          <button class="section-tab ${i === secIdx ? 'active' : ''}" data-sec="${i}">
            ${SECTION_LABELS[s.type] || s.type} (${s.answers.length})
          </button>
        `).join('')}
      </aside>

      <div class="practice-main">
        <div class="progress-bar-wrap">
          <div class="progress-meta">
            <span>${SECTION_LABELS[section.type]} · 第 ${qIdx + 1} / ${total} 题</span>
            <span>${chMeta?.title || ''}</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:${((qIdx + 1) / total * 100).toFixed(1)}%"></div>
          </div>
        </div>

        <div class="question-card">
          <div class="question-card-header">
            <span class="q-num">第 ${qIdx + 1} 题</span>
            <span class="q-type-tag">${SECTION_LABELS[section.type]}</span>
          </div>
          <div class="question-text">${esc(qText)}</div>
          <div class="answer-area">${answerUI}</div>
          ${(section.type === 'short' || section.type === 'calc') ? `
            <div class="ref-answer ${submitted ? 'show' : ''}">
              <strong>参考答案：</strong><br>${typeof answer === 'string' ? esc(answer) : esc(JSON.stringify(answer))}
            </div>` : ''}
        </div>

        <div class="feedback ${submitted ? 'show' : ''} ${isCorrect ? 'ok' : 'no'}">
          ${submitted ? (isCorrect ? '回答正确' : `回答错误，正确答案：${formatAnswer(section, answer)}`) : ''}
        </div>

        <div class="action-bar">
          <button class="btn btn-secondary" id="prevQ" ${qIdx === 0 && secIdx === 0 ? 'disabled' : ''}>上一题</button>
          ${!submitted
            ? `<button class="btn btn-primary" id="submitQ">${section.type === 'short' || section.type === 'calc' ? '查看答案' : '提交答案'}</button>`
            : `<button class="btn btn-primary" id="nextQ">${qIdx < total - 1 || secIdx < ch.sections.length - 1 ? '下一题' : '返回章节'}</button>`}
        </div>
      </div>
    </div>
  `;
}

function renderProgressView() {
  const stats = getProgressStats();
  const items = ANSWERS.chapters.map(ch => {
    const pg = getChapterProgress(ch.id);
    return { ...ch, ...pg, pct: pg.total ? pg.done / pg.total : 0 };
  }).filter(i => i.total > 0);

  return `
    <div class="page-header">
      <h1>学习进度</h1>
      <p>答对 ${stats.correct} 题 · 答错 ${stats.done - stats.correct} 题 · 正确率 ${stats.done ? Math.round(stats.correct / stats.done * 100) : 0}%</p>
    </div>
    <div class="progress-table">
      <div class="progress-row header">
        <span>章节</span><span>进度</span><span>完成</span><span>比例</span>
      </div>
      ${items.map(item => `
        <div class="progress-row">
          <span>${item.title}</span>
          <div class="progress-bar-inline">
            <div class="progress-bar-inline-fill" style="width:${(item.pct * 100).toFixed(0)}%"></div>
          </div>
          <span>${item.done} / ${item.total}</span>
          <span>${Math.round(item.pct * 100)}%</span>
        </div>
      `).join('')}
    </div>
  `;
}

function renderAbout() {
  return `
    <div class="page-header"><h1>关于</h1></div>
    <div class="about-content">
      <p><strong>${META.title}</strong></p>
      <p>井控专项在线练习平台</p>
      <p>本站为专项习题练习网页，已将全书 ${totalQuestions()} 道习题转为文字版，涵盖井控基础知识 15 章、钻井井控及井下作业井控初/中/高级综合试题。</p>
      <p>支持单选、判断、填空等题型即时判分，学习进度保存在浏览器本地。</p>
    </div>
  `;
}

function bindEvents() {
  document.querySelectorAll('.chapter-card').forEach(el => {
    el.onclick = () => startPractice(el.dataset.section, el.dataset.chapter);
  });

  document.getElementById('backHome')?.addEventListener('click', () => navigate('home'));

  document.querySelectorAll('.section-tab').forEach(el => {
    el.onclick = () => {
      state.practice = { sectionIdx: +el.dataset.sec, questionIdx: 0, selected: null, submitted: false, fillValues: [] };
      render(); bindEvents();
    };
  });

  document.querySelectorAll('.option-btn').forEach(el => {
    if (!state.practice.submitted) {
      el.onclick = () => { state.practice.selected = el.dataset.opt; render(); bindEvents(); };
    }
  });

  document.querySelectorAll('.judge-btn').forEach(el => {
    if (!state.practice.submitted) {
      el.onclick = () => { state.practice.selected = el.dataset.judge === 'true'; render(); bindEvents(); };
    }
  });

  document.querySelectorAll('.fill-input').forEach(el => {
    el.oninput = () => {
      const idx = +el.dataset.fill;
      const sec = answerMap[state.chapterId].sections[state.practice.sectionIdx];
      const ans = sec.answers[state.practice.questionIdx];
      if (!state.practice.fillValues.length) {
        state.practice.fillValues = Array(Array.isArray(ans) ? ans.length : 1).fill('');
      }
      state.practice.fillValues[idx] = el.value;
    };
  });

  document.getElementById('submitQ')?.addEventListener('click', () => {
    const ch = answerMap[state.chapterId];
    const sec = ch.sections[state.practice.sectionIdx];
    const ans = sec.answers[state.practice.questionIdx];
    let selected = state.practice.selected;
    if (sec.type === 'fill') selected = state.practice.fillValues;
    if (sec.type === 'short' || sec.type === 'calc') selected = 'viewed';
    if (selected === null && sec.type !== 'short' && sec.type !== 'calc') return;

    const correct = (sec.type === 'short' || sec.type === 'calc') ? true : checkAnswer(sec, ans, selected);
    const progress = loadProgress();
    progress[qKey(state.chapterId, state.practice.sectionIdx, state.practice.questionIdx)] = { selected, submitted: true, correct };
    saveProgress(progress);
    state.practice.submitted = true;
    render(); bindEvents();
  });

  document.getElementById('nextQ')?.addEventListener('click', () => {
    const ch = answerMap[state.chapterId];
    const sec = ch.sections[state.practice.sectionIdx];
    if (state.practice.questionIdx < sec.answers.length - 1) {
      state.practice.questionIdx++;
    } else if (state.practice.sectionIdx < ch.sections.length - 1) {
      state.practice.sectionIdx++;
      state.practice.questionIdx = 0;
    } else {
      navigate('home');
      return;
    }
    state.practice.selected = null;
    state.practice.submitted = false;
    state.practice.fillValues = [];
    render(); bindEvents();
  });

  document.getElementById('prevQ')?.addEventListener('click', () => {
    if (state.practice.questionIdx > 0) {
      state.practice.questionIdx--;
    } else if (state.practice.sectionIdx > 0) {
      state.practice.sectionIdx--;
      state.practice.questionIdx = answerMap[state.chapterId].sections[state.practice.sectionIdx].answers.length - 1;
    }
    state.practice.selected = null;
    state.practice.submitted = false;
    state.practice.fillValues = [];
    render(); bindEvents();
  });
}

function render() {
  renderNav();
  const main = document.getElementById('main');
  const views = {
    home: renderHome,
    practice: renderPractice,
    'progress-view': renderProgressView,
    'about-view': renderAbout,
  };
  main.innerHTML = (views[state.view] || renderHome)();
  bindEvents();

  if (state.view === 'practice') {
    const saved = loadProgress()[qKey(state.chapterId, state.practice.sectionIdx, state.practice.questionIdx)];
    if (saved?.submitted) {
      state.practice.submitted = true;
      if (state.practice.selected === null && saved.selected !== undefined) state.practice.selected = saved.selected;
      const sec = answerMap[state.chapterId]?.sections[state.practice.sectionIdx];
      if (sec?.type === 'fill' && saved.selected) state.practice.fillValues = saved.selected;
    }
  }
}

render();
