/* The page: pick files, and see which ones are the same file.

   The page cannot walk a folder, so it works on what the person picks, and says
   so. Everything is read and hashed in the tab: nothing is uploaded. */
(function () {
  'use strict';

  const TEXT = {
    ar: {
      title: '\u0627\u0644\u0645\u0644\u0641\u0627\u062a \u0627\u0644\u0645\u062a\u0643\u0631\u0631\u0629',
      lede: '\u0627\u062e\u062a\u0627\u0631 \u0645\u0644\u0641\u0627\u062a\u060c \u0648\u0634\u0648\u0641 \u0623\u0646\u0647\u064a \u0641\u064a\u0647\u0645 \u0646\u0641\u0633 \u0627\u0644\u0645\u0644\u0641 \u0628\u0627\u0644\u0638\u0628\u0637\u060c \u0648\u0643\u0627\u0645 \u0645\u0633\u0627\u062d\u0629 \u0645\u0645\u0643\u0646 \u062a\u0631\u062c\u0639.',
      lang: 'EN', pickHeading: '\u0627\u0644\u0645\u0644\u0641\u0627\u062a',
      pick: '\u0627\u062e\u062a\u0627\u0631 \u0645\u0644\u0641\u0627\u062a',
      find: '\u062f\u0648\u0651\u0631 \u0639\u0644\u0649 \u0627\u0644\u0645\u062a\u0643\u0631\u0631',
      privacy: 'الصفحة بتقرا طرفي كل ملف في المتصفح، والملف كله بس لو الطرفين اتطابقوا. مفيش أي حاجة بتترفع.',
      resultHeading: '\u0627\u0644\u0646\u062a\u064a\u062c\u0629',
      files: '\u0645\u0644\u0641\u0627\u062a',
      pairs: '\u0645\u0642\u0627\u0631\u0646\u0627\u062a \u0644\u0648 \u0642\u0627\u0631\u0646\u0651\u0627 \u0643\u0644 \u062d\u0627\u062c\u0629 \u0628\u0627\u0644\u0643\u0644',
      full: '\u0645\u0644\u0641\u0627\u062a \u0627\u062a\u0642\u0631\u062a \u0643\u0644\u0647\u0627',
      sizeGroups: '\u0645\u0642\u0627\u0633\u0627\u062a \u0645\u062a\u0634\u0627\u0628\u0647\u0629',
      partial: '\u0628\u0635\u0645\u0627\u062a \u0633\u0631\u064a\u0639\u0629',
      wasted: '\u0645\u0633\u0627\u062d\u0629 \u0645\u0645\u0643\u0646 \u062a\u0631\u062c\u0639',
      none: '\u0645\u0641\u064a\u0634 \u0645\u0644\u0641\u0627\u062a \u0645\u062a\u0643\u0631\u0631\u0629 \u0641\u064a \u0627\u0644\u0644\u064a \u0627\u062e\u062a\u0631\u062a\u0647.',
      keep: '\u0633\u064a\u0628', copy: '\u0646\u0633\u062e\u0629',
      choose: '\u0627\u062e\u062a\u0627\u0631 \u0645\u0644\u0641\u0627\u062a \u0627\u0644\u0623\u0648\u0644.',
      readFailed: '\u0645\u0642\u062f\u0631\u0646\u0627\u0634 \u0646\u0642\u0631\u0627 \u0645\u0644\u0641.',
      noCrypto: '\u0627\u0644\u0635\u0641\u062d\u0629 \u0645\u062d\u062a\u0627\u062c\u0629 \u0627\u062a\u0635\u0627\u0644 \u0622\u0645\u0646 (https) \u0639\u0634\u0627\u0646 \u062a\u0642\u062f\u0631 \u062a\u0628\u0635\u0645 \u0627\u0644\u0645\u0644\u0641\u0627\u062a.',
      foot: '\u0627\u0644\u0641\u0643\u0631\u0629: \u0627\u0644\u0645\u0642\u0627\u0631\u0646\u0629 \u0627\u0644\u0643\u0627\u0645\u0644\u0629 \u0644\u0643\u0644 \u0632\u0648\u062c \u0628\u062a\u0643\u0628\u0631 \u0628\u0633\u0631\u0639\u0629\u060c \u0641\u0628\u0646\u0642\u0627\u0631\u0646 \u0627\u0644\u0645\u0642\u0627\u0633 \u0627\u0644\u0623\u0648\u0644\u060c \u0648\u0628\u0639\u062f\u064a\u0646 \u0637\u0631\u0641\u064a \u0627\u0644\u0645\u0644\u0641\u060c \u0648\u0628\u0639\u062f\u064a\u0646 \u0627\u0644\u0645\u0644\u0641 \u0643\u0644\u0647.',
      skipped: 'اتخطينا',
      tooBig: 'أكبر من 200 ميجا، فالمتصفح مش هيقراه كله عشان يتأكد منه',
      unreadable: 'مقدرناش نقراه',
    },
    en: {
      title: 'Duplicate files',
      lede: 'Pick some files and see which ones are the same file, and how much space that would give back.',
      lang: '\u0639', pickHeading: 'The files', pick: 'Pick files',
      find: 'Find the duplicates',
      privacy: 'The page reads the two ends of each file in the browser, and the whole file only when the ends match. Nothing is uploaded.',
      resultHeading: 'The answer',
      files: 'files', pairs: 'comparisons if every pair was compared',
      full: 'whole files read', partial: 'cheap fingerprints', sizeGroups: 'sizes shared',
      wasted: 'space that would come back',
      none: 'No duplicates in what you picked.',
      keep: 'keep', copy: 'copy',
      choose: 'Pick some files first.', readFailed: 'That file could not be read.',
      noCrypto: 'This page needs a secure (https) connection before it can fingerprint files.',
      foot: 'The idea: comparing every pair grows fast, so the size is checked first, then the two ends of the file, then the whole file. That is what keeps a thousand files from being a million comparisons.',
      skipped: 'Skipped',
      tooBig: 'over 200 MB, so the browser will not read it whole to confirm it',
      unreadable: 'could not be read',
    },
  };

  let lang = 'ar';
  let picked = [];
  let lastResult = null;

  const el = (id) => document.getElementById(id);
  const t = () => TEXT[lang];

  function setLang(next) {
    lang = next;
    document.documentElement.lang = lang === 'ar' ? 'ar' : 'en';
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.title = t().title;
    el('title').textContent = t().title;
    el('lede').textContent = t().lede;
    el('lang-button').textContent = t().lang;
    el('pick-heading').textContent = t().pickHeading;
    el('pick').textContent = t().pick;
    el('find').textContent = t().find;
    el('privacy').textContent = t().privacy;
    el('result-heading').textContent = t().resultHeading;
    el('foot').textContent = t().foot;
    el('lang-button').setAttribute('aria-label', lang === 'ar' ? 'English' : '\u0627\u0644\u0639\u0631\u0628\u064a\u0629');
    if (lastResult) render(lastResult);
  }

  function human(size) {
    const units = ['B', 'KB', 'MB', 'GB'];
    let value = size;
    let unit = 0;
    while (value >= 1024 && unit < units.length - 1) {
      value /= 1024;
      unit += 1;
    }
    return (unit === 0 ? String(Math.round(value)) : value.toFixed(1)) + ' ' + units[unit];
  }

  function stat(value, label) {
    const box = document.createElement('div');
    box.className = 'stat';
    const big = document.createElement('b');
    big.dir = 'ltr';
    big.textContent = String(value);
    const small = document.createElement('span');
    small.textContent = label;
    box.appendChild(big);
    box.appendChild(small);
    return box;
  }

  function showError(message) {
    const box = el('error');
    box.textContent = message;
    box.classList.remove('hidden');
  }

  /* The File itself is kept, not its contents: the engine reads the ranges it
     needs, so picking a folder of videos does not pull all of it into memory. */
  async function readFiles(fileList) {
    const items = [];
    for (const file of fileList) {
      items.push({ name: file.webkitRelativePath || file.name, size: file.size, file });
    }
    return items;
  }

  function render(result) {
    const counters = el('counters');
    counters.textContent = '';
    counters.appendChild(stat(result.counters.files, t().files));
    counters.appendChild(stat(result.counters.pairsIfCompared, t().pairs));
    counters.appendChild(stat(result.counters.sizeGroups, t().sizeGroups));
    counters.appendChild(stat(result.counters.partialHashes, t().partial));
    counters.appendChild(stat(result.counters.fullHashes, t().full));
    counters.appendChild(stat(human(result.wasted), t().wasted));

    const box = el('groups');
    box.textContent = '';
    if (!result.groups.length) {
      const none = document.createElement('p');
      none.className = 'note';
      none.textContent = t().none;
      box.appendChild(none);
    }
    result.groups.forEach((group, index) => {
      const card = document.createElement('div');
      card.className = 'group';
      const head = document.createElement('div');
      head.className = 'head';
      const title = document.createElement('span');
      title.dir = 'ltr';
      title.textContent = (index + 1) + '. ' + human(group[0].size) + ' x ' + group.length;
      const freed = document.createElement('span');
      freed.dir = 'ltr';
      freed.textContent = human(group[0].size * (group.length - 1));
      head.appendChild(title);
      head.appendChild(freed);
      card.appendChild(head);
      group.forEach((entry, position) => {
        const path = document.createElement('div');
        path.className = 'path' + (position === 0 ? ' keep' : '');
        path.textContent = (position === 0 ? t().keep : t().copy) + '  ' + entry.name;
        card.appendChild(path);
      });
      box.appendChild(card);
    });
    (result.skipped || []).forEach((entry) => {
      const line = document.createElement('p');
      line.className = 'note';
      const why = entry.code === 'tooBig' ? t().tooBig : t().unreadable;
      line.textContent = t().skipped + ': ' + entry.name + ' - ' + why;
      box.appendChild(line);
    });
    el('result-card').classList.remove('hidden');
  }

  async function find() {
    el('error').classList.add('hidden');
    if (!picked.length) {
      showError(t().choose);
      return;
    }
    if (!window.crypto || !window.crypto.subtle) {
      showError(t().noCrypto);
      return;
    }
    try {
      lastResult = await dupesEngine.findDuplicates(picked);
      render(lastResult);
    } catch (problem) {
      showError(problem.message || t().readFailed);
    }
  }

  el('lang-button').addEventListener('click', () => setLang(lang === 'ar' ? 'en' : 'ar'));
  el('find').addEventListener('click', find);
  el('files').addEventListener('change', async (event) => {
    el('error').classList.add('hidden');
    try {
      picked = await readFiles(event.target.files || []);
    } catch (problem) {
      showError(problem.message || t().readFailed);
    }
  });
  setLang('ar');
}());
