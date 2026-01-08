// NOTE: This is only a placeholder since apply_patch requires a valid patch structure.
// 스크립트 로드 확인
console.log('script.js 로드됨');
console.log('현재 시간:', new Date().toISOString());

// 즉시 실행 테스트
(function() {
    console.log('즉시 실행 함수 실행됨');
    const testBtn = document.getElementById('create-project-btn');
    console.log('즉시 실행 시점의 create-project-btn:', testBtn);
    
    // DOMContentLoaded가 이미 발생했을 수도 있으므로 확인
    if (document.readyState === 'loading') {
        console.log('문서 로딩 중...');
    } else if (document.readyState === 'interactive') {
        console.log('문서 인터랙티브 상태');
    } else if (document.readyState === 'complete') {
        console.log('문서 로드 완료 상태');
        const btn = document.getElementById('create-project-btn');
        console.log('문서 완료 시점의 create-project-btn:', btn);
    }
})();

// API 기본 URL
const API_BASE_URL = '/api/dashboard';

// 전역 상태
let state = {
    projects: [],
    selectedProject: '',
    selectedContribution: '',
    selectedDifficulty: '',
    currentPage: 1,
    perPage: 10,
    totalPages: 1,
    totalItems: 0,
    selectedIssueId: null,
    selectedIssueInvalid: false,
    filterOptions: {
        contribution_suitability: [],
        technical_difficulty: []
    }
};

// DOM 요소 (나중에 초기화됨)
let elements = {};

// DOM 요소 초기화 함수
function initializeElements() {
    elements = {
        projectSearch: document.getElementById('project-search'),
        projectDropdown: document.getElementById('project-dropdown'),
        contributionSelect: document.getElementById('contribution-select'),
        difficultySelect: document.getElementById('difficulty-select'),
        githubUrlInput: document.getElementById('github-url-input'),
        processBtn: document.getElementById('process-btn'),
        processMessage: document.getElementById('process-message'),
        dashboardTitle: document.getElementById('dashboard-title'),
        dashboardIcon: document.getElementById('dashboard-icon'),
        dashboardTitleText: document.getElementById('dashboard-title-text'),
        infoMessage: document.getElementById('info-message'),
        issuesSection: document.getElementById('issues-section'),
        issuesContainer: document.getElementById('issues-container'),
        pageSelect: document.getElementById('page-select'),
        pageInfo: document.getElementById('page-info'),
        pageTotal: document.getElementById('page-total'),
        pagePrev: document.getElementById('page-prev'),
        pageNext: document.getElementById('page-next'),
        resetFiltersBtn: document.getElementById('reset-filters-btn'),
        createProjectBtn: document.getElementById('create-project-btn'),
        loading: document.getElementById('loading'),
        errorMessage: document.getElementById('error-message'),
        modal: document.getElementById('issueModal'),
        modalBody: document.getElementById('modal-body'),
        projectModal: document.getElementById('projectModal'),
        projectUrlInput: document.getElementById('project-url-input'),
        projectSubmitBtn: document.getElementById('project-submit-btn'),
        projectModalMessage: document.getElementById('project-modal-message')
    };
    
    console.log('DOM 요소 초기화 완료:', {
        createProjectBtn: elements.createProjectBtn,
        projectModal: elements.projectModal,
        createProjectBtnExists: !!elements.createProjectBtn
    });
}

// 초기화
document.addEventListener('DOMContentLoaded', async () => {
    console.log('DOMContentLoaded 이벤트 발생');
    
    // DOM 요소 초기화
    initializeElements();
    
    await loadProjects();
    setupEventListeners();
    
    // URL 파라미터에서 선택된 이슈 확인
    const urlParams = new URLSearchParams(window.location.search);
    const selectedIssueId = urlParams.get('selected_issue_id');
    if (selectedIssueId) {
        state.selectedIssueId = parseInt(selectedIssueId);
        // URL 파라미터 제거
        window.history.replaceState({}, document.title, window.location.pathname);
    }
    
    // 초기 화면 표시 (프로젝트가 선택되지 않았을 때)
    updateInfoMessage();
});

// 이벤트 리스너 설정
function setupEventListeners() {
    console.log('setupEventListeners 호출됨');
    console.log('createProjectBtn 존재 여부:', !!elements.createProjectBtn);
    console.log('createProjectBtn 요소:', elements.createProjectBtn);
    
    // 프로젝트 검색 입력
    if (elements.projectSearch) {
        elements.projectSearch.addEventListener('input', handleProjectSearch);
        elements.projectSearch.addEventListener('focus', showProjectDropdown);
        elements.projectSearch.addEventListener('blur', () => {
            // 클릭 이벤트가 먼저 처리되도록 약간의 지연
            setTimeout(() => hideProjectDropdown(), 200);
        });
    }
    
    if (elements.contributionSelect) {
        elements.contributionSelect.addEventListener('change', handleFilterChange);
    }
    if (elements.difficultySelect) {
        elements.difficultySelect.addEventListener('change', handleFilterChange);
    }
    if (elements.pageSelect) {
        elements.pageSelect.addEventListener('change', handlePageChange);
    }
    if (elements.pagePrev) {
        elements.pagePrev.addEventListener('click', handlePagePrev);
    }
    if (elements.pageNext) {
        elements.pageNext.addEventListener('click', handlePageNext);
    }
    if (elements.resetFiltersBtn) {
        elements.resetFiltersBtn.addEventListener('click', handleResetFilters);
    }
    if (elements.dashboardIcon) {
        elements.dashboardIcon.addEventListener('click', handleDashboardTitleClick);
    }
    if (elements.createProjectBtn) {
        console.log('createProjectBtn에 이벤트 리스너 추가 중...');
        elements.createProjectBtn.addEventListener('click', function(e) {
            console.log('=== createProjectBtn 클릭 이벤트 발생! ===');
            console.log('이벤트 객체:', e);
            console.log('이벤트 타겟:', e.target);
            console.log('현재 타임스탬프:', new Date().toISOString());
            e.preventDefault();
            e.stopPropagation();
            console.log('openProjectModal 호출 전');
            openProjectModal();
            console.log('openProjectModal 호출 후');
        });
        console.log('createProjectBtn 이벤트 리스너 추가 완료');
        
        // 추가 테스트: 직접 클릭 이벤트 확인
        elements.createProjectBtn.addEventListener('mousedown', function(e) {
            console.log('createProjectBtn mousedown 이벤트 발생!', e);
        });
        elements.createProjectBtn.addEventListener('mouseup', function(e) {
            console.log('createProjectBtn mouseup 이벤트 발생!', e);
        });
    } else {
        console.error('createProjectBtn 요소를 찾을 수 없습니다!');
        // 대체 방법: 직접 요소를 찾아서 이벤트 리스너 추가
        const btn = document.getElementById('create-project-btn');
        if (btn) {
            console.log('직접 찾은 create-project-btn에 이벤트 리스너 추가');
            btn.addEventListener('click', function(e) {
                console.log('직접 찾은 버튼 클릭 이벤트 발생!', e);
                openProjectModal();
            });
        } else {
            console.error('create-project-btn ID를 가진 요소를 찾을 수 없습니다!');
        }
    }
    if (elements.projectSubmitBtn) {
        elements.projectSubmitBtn.addEventListener('click', handleProjectSubmit);
    }
    if (elements.projectUrlInput) {
        elements.projectUrlInput.addEventListener('blur', () => validateProjectUrl(true));
        elements.projectUrlInput.addEventListener('input', clearProjectUrlError);
    }
    if (elements.githubUrlInput) {
        elements.githubUrlInput.addEventListener('input', handleGithubUrlInput);
    }
    if (elements.processBtn) {
        elements.processBtn.addEventListener('click', handleProcessClick);
    }
    
    // 모달 닫기
    window.onclick = function(event) {
        if (event.target === elements.modal) {
            closeModal();
        }
        if (event.target === elements.projectModal) {
            closeProjectModal();
        }
    };
    
    // 전역 함수로 등록 (HTML onclick에서 사용)
    window.closeProjectModal = closeProjectModal;
}

// 프로젝트 목록 로드
async function loadProjects() {
    try {
        const response = await fetch(`${API_BASE_URL}/projects`);
        if (!response.ok) throw new Error('프로젝트 목록을 불러올 수 없습니다');
        
        state.projects = await response.json();
        
        // 드롭다운 옵션 업데이트
        updateProjectDropdown(state.projects);
        
        // URL 파라미터에서 프로젝트 선택 확인
        const urlParams = new URLSearchParams(window.location.search);
        const projectParam = urlParams.get('project');
        if (projectParam && state.projects.includes(projectParam)) {
            elements.projectSearch.value = projectParam;
            state.selectedProject = projectParam;
            handleProjectChange();
        } else {
            // 프로젝트가 선택되지 않았으면 안내 메시지 표시
            updateInfoMessage();
        }
    } catch (error) {
        showError('프로젝트 목록을 불러오는 중 오류가 발생했습니다: ' + error.message);
    }
}

// 프로젝트 드롭다운 업데이트
function updateProjectDropdown(projects, filter = '') {
    const dropdown = elements.projectDropdown;
    
    // "전체" 옵션 추가
    const allOption = document.createElement('div');
    allOption.className = 'searchable-select-option';
    allOption.setAttribute('data-value', '');
    allOption.textContent = '전체';
    allOption.addEventListener('click', () => selectProject(''));
    dropdown.innerHTML = '';
    dropdown.appendChild(allOption);
    
    const filteredProjects = filter 
        ? projects.filter(p => p.toLowerCase().includes(filter.toLowerCase()))
        : projects;
    
    filteredProjects.forEach(project => {
        const option = document.createElement('div');
        option.className = 'searchable-select-option';
        option.setAttribute('data-value', project);
        option.textContent = project;
        option.addEventListener('click', () => selectProject(project));
        dropdown.appendChild(option);
    });
    
    if (filteredProjects.length === 0 && filter) {
        const noResult = document.createElement('div');
        noResult.className = 'searchable-select-option disabled';
        noResult.textContent = '검색 결과가 없습니다';
        dropdown.appendChild(noResult);
    }
}

// 프로젝트 검색 핸들러
function handleProjectSearch(event) {
    const searchTerm = event.target.value;
    updateProjectDropdown(state.projects, searchTerm);
    showProjectDropdown();
}

// 프로젝트 선택
function selectProject(project) {
    elements.projectSearch.value = project || '';
    state.selectedProject = project || '';
    hideProjectDropdown();
    handleProjectChange();
}

// 드롭다운 표시/숨김
function showProjectDropdown() {
    elements.projectDropdown.style.display = 'block';
}

function hideProjectDropdown() {
    elements.projectDropdown.style.display = 'none';
}

// 프로젝트 변경 핸들러
async function handleProjectChange() {
    // state.selectedProject는 이미 selectProject에서 설정됨
    state.selectedContribution = '';
    state.selectedDifficulty = '';
    state.currentPage = 1;
    
    // 필터 옵션 업데이트
    await loadFilterOptions();
    
    // 필터 선택 초기화
    elements.contributionSelect.value = '';
    elements.difficultySelect.value = '';
    
    // 필터 활성화/비활성화
    const isProjectSelected = state.selectedProject !== '';
    elements.contributionSelect.disabled = !isProjectSelected;
    elements.difficultySelect.disabled = !isProjectSelected;
    
    // UI 업데이트
    updateDashboardTitle();
    updateInfoMessage();
    loadIssues();
}

// 필터 옵션 로드
async function loadFilterOptions() {
    try {
        const url = state.selectedProject 
            ? `${API_BASE_URL}/filter-options?project_name=${encodeURIComponent(state.selectedProject)}`
            : `${API_BASE_URL}/filter-options`;
        
        const response = await fetch(url);
        if (!response.ok) throw new Error('필터 옵션을 불러올 수 없습니다');
        
        state.filterOptions = await response.json();
        
        // 기여 적합성 옵션 업데이트
        elements.contributionSelect.innerHTML = '<option value="">기여 적합성</option>';
        state.filterOptions.contribution_suitability.forEach(option => {
            const opt = document.createElement('option');
            opt.value = option;
            opt.textContent = getContributionFilterLabel(option);
            elements.contributionSelect.appendChild(opt);
        });
        
        // 이슈 난이도 옵션 업데이트
        elements.difficultySelect.innerHTML = '<option value="">이슈 난이도</option>';
        state.filterOptions.technical_difficulty.forEach(option => {
            const opt = document.createElement('option');
            opt.value = option;
            opt.textContent = getDifficultyFilterLabel(option);
            elements.difficultySelect.appendChild(opt);
        });
    } catch (error) {
        console.error('필터 옵션 로드 오류:', error);
    }
}

// 필터 변경 핸들러
function handleFilterChange() {
    state.selectedContribution = elements.contributionSelect.value;
    state.selectedDifficulty = elements.difficultySelect.value;
    state.currentPage = 1;
    elements.pageSelect.value = 1;
    loadIssues();
}

// 페이지 변경 핸들러
function handlePageChange() {
    const newPage = parseInt(elements.pageSelect.value);
    if (newPage >= 1 && newPage <= state.totalPages) {
        state.currentPage = newPage;
        loadIssues();
    } else {
        elements.pageSelect.value = state.currentPage;
    }
}

// 이전 페이지
function handlePagePrev() {
    if (state.currentPage > 1) {
        state.currentPage--;
        elements.pageSelect.value = state.currentPage;
        loadIssues();
    }
}

// 다음 페이지
function handlePageNext() {
    if (state.currentPage < state.totalPages) {
        state.currentPage++;
        elements.pageSelect.value = state.currentPage;
        loadIssues();
    }
}

// 페이징 버튼 상태 업데이트
function updatePaginationButtons() {
    elements.pagePrev.disabled = state.currentPage <= 1;
    elements.pageNext.disabled = state.currentPage >= state.totalPages;
    elements.pageSelect.value = state.currentPage;
}

// 대시보드 제목 클릭 핸들러 (초기 화면으로 돌아가기)
async function handleDashboardTitleClick() {
    // 프로젝트 초기화
    elements.projectSearch.value = '';
    state.selectedProject = '';
    
    // 필터 초기화
    elements.contributionSelect.value = '';
    elements.difficultySelect.value = '';
    state.selectedContribution = '';
    state.selectedDifficulty = '';
    
    // 필터 비활성화
    elements.contributionSelect.disabled = true;
    elements.difficultySelect.disabled = true;
    
    // 페이지 초기화
    state.currentPage = 1;
    
    // 필터 옵션 초기화
    state.filterOptions = {
        contribution_suitability: [],
        technical_difficulty: []
    };
    
    // 드롭다운 초기화
    elements.contributionSelect.innerHTML = '<option value="">기여 적합성</option>';
    elements.difficultySelect.innerHTML = '<option value="">이슈 난이도</option>';
    
    // 프로젝트 드롭다운 업데이트
    updateProjectDropdown(state.projects);
    hideProjectDropdown();
    
    // UI 업데이트
    updateDashboardTitle();
    updateInfoMessage();
    
    // 이슈 목록 숨기기
    if (elements.issuesSection) {
        elements.issuesSection.style.display = 'none';
    }
}

// 필터 초기화 핸들러
async function handleResetFilters() {
    // 프로젝트는 유지하고, 기여 적합성과 이슈 난이도 필터만 초기화
    elements.contributionSelect.value = '';
    elements.difficultySelect.value = '';
    state.selectedContribution = '';
    state.selectedDifficulty = '';
    
    // 페이지 초기화
    state.currentPage = 1;
    
    // 필터 옵션 다시 로드 (프로젝트가 선택되어 있다면)
    if (state.selectedProject) {
        await loadFilterOptions();
    } else {
        // 프로젝트가 없으면 필터 옵션 초기화
        state.filterOptions = {
            contribution_suitability: [],
            technical_difficulty: []
        };
        elements.contributionSelect.innerHTML = '<option value="">기여 적합성</option>';
        elements.difficultySelect.innerHTML = '<option value="">이슈 난이도</option>';
    }
    
    // 필터 선택 초기화
    elements.contributionSelect.value = '';
    elements.difficultySelect.value = '';
    
    // 프로젝트가 선택되어 있으면 이슈 목록 새로고침
    if (state.selectedProject) {
        loadIssues();
    } else {
        // 프로젝트가 없으면 이슈 목록 숨기기
        if (elements.issuesSection) {
            elements.issuesSection.style.display = 'none';
        }
    }
}

// 이슈 목록 로드
async function loadIssues() {
    if (!state.selectedProject) {
        elements.issuesSection.style.display = 'none';
        updateInfoMessage();
        return;
    }
    
    elements.loading.style.display = 'block';
    elements.issuesSection.style.display = 'none';
    elements.errorMessage.style.display = 'none';
    
    try {
        const params = new URLSearchParams({
            project_name: state.selectedProject,
            page: state.currentPage,
            per_page: state.perPage
        });
        
        if (state.selectedContribution) {
            params.append('contribution_suitability', state.selectedContribution);
        }
        if (state.selectedDifficulty) {
            params.append('technical_difficulty', state.selectedDifficulty);
        }
        
        const response = await fetch(`${API_BASE_URL}/issues?${params}`);
        if (!response.ok) throw new Error('이슈 목록을 불러올 수 없습니다');
        
        const data = await response.json();
        state.totalPages = data.total_pages;
        state.totalItems = data.total;
        
        // 페이지 정보 업데이트
        elements.pageSelect.max = state.totalPages;
        elements.pageTotal.textContent = state.totalPages;
        elements.pageInfo.textContent = `총 ${data.total}개의 이슈`;
        updatePaginationButtons();
        
        // 이슈 카드 렌더링
        renderIssues(data.issues);
        
        elements.loading.style.display = 'none';
        elements.issuesSection.style.display = 'block';
    } catch (error) {
        elements.loading.style.display = 'none';
        showError('이슈 목록을 불러오는 중 오류가 발생했습니다: ' + error.message);
    }
}

// 이슈 카드 렌더링
function renderIssues(issues) {
    elements.issuesContainer.innerHTML = '';
    
    if (issues.length === 0) {
        elements.issuesContainer.innerHTML = '<div class="issues-empty">선택한 조건에 맞는 이슈가 없습니다.</div>';
        return;
    }
    
    issues.forEach(issue => {
        const item = document.createElement('div');
        item.className = 'issue-item';
        item.setAttribute('data-issue-id', issue.id);
        item.setAttribute('data-is-invalid', issue.is_invalid || false);
        
        
        // 상태 아이콘 (GitHub 스타일 - 열림 상태)
        const statusIcon = '<svg class="issue-status-icon" width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M8 9.5a1.5 1.5 0 100-3 1.5 1.5 0 000 3z"></path><path fill-rule="evenodd" d="M8 0a8 8 0 100 16A8 8 0 008 0zM1.5 8a6.5 6.5 0 1113 0 6.5 6.5 0 01-13 0z"></path></svg>';
        
        // 메타 정보 생성 (기여 적합성과 난이도)
        const metaInfo = [];
        if (issue.contribution_suitability) {
            const metaText = getContributionMetaLabel(issue.contribution_suitability);
            metaInfo.push(`<span class="issue-meta-item">${escapeHtml(metaText)}</span>`);
        }
        if (issue.technical_difficulty) {
            const metaText = getDifficultyMetaLabel(issue.technical_difficulty);
            metaInfo.push(`<span class="issue-meta-item">${escapeHtml(metaText)}</span>`);
        }
        
        item.innerHTML = `
            <div class="issue-item-content">
                <div class="issue-item-icon">
                    ${statusIcon}
                </div>
                <div class="issue-item-main">
                    <div class="issue-item-header">
                        <span class="issue-title-text">${escapeHtml(issue.issue_title || '제목 없음')}</span>
                    </div>
                    <div class="issue-item-meta">
                        ${metaInfo.join('')}
                    </div>
                </div>
            </div>
        `;
        
        item.addEventListener('click', () => openModal(issue));
        elements.issuesContainer.appendChild(item);
    });
}

// 날짜 포맷팅 함수
function formatDate(date) {
    const now = new Date();
    const diff = now - date;
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));
    
    if (days === 0) {
        return '오늘';
    } else if (days === 1) {
        return '어제';
    } else if (days < 7) {
        return `${days}일 전`;
    } else if (days < 30) {
        const weeks = Math.floor(days / 7);
        return `${weeks}주 전`;
    } else if (days < 365) {
        const months = Math.floor(days / 30);
        return `${months}개월 전`;
    } else {
        const years = Math.floor(days / 365);
        return `${years}년 전`;
    }
}

// 기여 적합성 라벨 변환 함수
function getContributionLabel(value) {
    const labels = {
        '상': '상 (높음)',
        '중': '중 (보통)',
        '하': '하 (낮음)'
    };
    return labels[value] || value;
}

// 기여 적합성 필터 라벨 함수 (필터 선택박스용)
function getContributionFilterLabel(value) {
    const labels = {
        '상': '높음',
        '중': '보통',
        '하': '낮음'
    };
    return labels[value] || value;
}

// 기여 적합성 툴팁 함수
function getContributionTooltip(value) {
    const tooltips = {
        '상': '기여 적합성: 높음 - 이슈에 기여하기에 매우 적합합니다',
        '중': '기여 적합성: 보통 - 이슈에 기여할 수 있습니다',
        '하': '기여 적합성: 낮음 - 이슈에 기여하기에 적합하지 않을 수 있습니다'
    };
    return tooltips[value] || `기여 적합성: ${value}`;
}

// 이슈 난이도 라벨 변환 함수 (사용 안 함)
function getDifficultyLabel(value) {
    const labels = {
        '상': '상 (어려움)',
        '중': '중 (보통)',
        '하': '하 (쉬움)'
    };
    return labels[value] || value;
}

// 이슈 난이도 필터 라벨 함수 (필터 선택박스용)
function getDifficultyFilterLabel(value) {
    const labels = {
        '상': '어려움',
        '중': '보통',
        '하': '쉬움'
    };
    return labels[value] || value;
}

// 이슈 난이도 툴팁 함수
function getDifficultyTooltip(value) {
    const tooltips = {
        '상': '이슈 난이도: 어려움 - 해결하기 어려운 이슈입니다',
        '중': '이슈 난이도: 보통 - 보통 수준의 난이도입니다',
        '하': '이슈 난이도: 쉬움 - 해결하기 쉬운 이슈입니다'
    };
    return tooltips[value] || `이슈 난이도: ${value}`;
}

// 기여 적합성 카드 라벨 함수 (이슈 카드용)
function getContributionCardLabel(value) {
    const labels = {
        '상': '기여: 높음',
        '중': '기여: 보통',
        '하': '기여: 낮음'
    };
    return labels[value] || `기여: ${value}`;
}

// 이슈 난이도 카드 라벨 함수 (이슈 카드용)
function getDifficultyCardLabel(value) {
    const labels = {
        '상': '난이도: 어려움',
        '중': '난이도: 보통',
        '하': '난이도: 쉬움'
    };
    return labels[value] || `난이도: ${value}`;
}

// 기여 적합성 메타 라벨 함수 (제목 밑 표시용)
function getContributionMetaLabel(value) {
    const labels = {
        '상': '기여 적합성: 높음',
        '중': '기여 적합성: 보통',
        '하': '기여 적합성: 낮음'
    };
    return labels[value] || `기여 적합성: ${value}`;
}

// 이슈 난이도 메타 라벨 함수 (제목 밑 표시용)
function getDifficultyMetaLabel(value) {
    const labels = {
        '상': '이슈 난이도: 어려움',
        '중': '이슈 난이도: 보통',
        '하': '이슈 난이도: 쉬움'
    };
    return labels[value] || `이슈 난이도: ${value}`;
}

// 모달 열기
function openModal(issue) {
    const summary = (issue.issue_summary || '-').replace(/\n/g, '<br>');
    const cause = (issue.issue_cause || '-').replace(/\n/g, '<br>');
    const isInvalid = issue.is_invalid || false;
    
    let buttonHtml = '';
    if (issue.issue_url) {
        buttonHtml = `<button class="modal-button" onclick="window.open('${escapeHtml(issue.issue_url)}', '_blank')">이슈 바로가기</button>`;
    }
    
    elements.modalBody.innerHTML = `
        <div class="modal-title">${escapeHtml(issue.issue_title || '-')}</div>
        <div class="modal-divider"></div>
        <div class="modal-section-title">이슈 요약</div>
        <div class="modal-section-content">${summary}</div>
        <div class="modal-section-title">이슈 원인</div>
        <div class="modal-section-content">${cause}</div>
        <div class="modal-divider"></div>
        <div class="modal-checkbox-container">
            <label class="modal-checkbox-label">
                <input type="checkbox" id="modal-invalid-checkbox" ${isInvalid ? 'checked' : ''}>
                <span>유효하지 않은 이슈로 표시</span>
            </label>
            <div id="modal-update-message" class="modal-message"></div>
        </div>
        ${buttonHtml}
    `;
    
    elements.modal.style.display = 'block';
    
    // 선택된 이슈 저장
    state.selectedIssueId = issue.id;
    state.selectedIssueInvalid = isInvalid;
    
    // 모달 내부 체크박스에 이벤트 리스너 추가
    const modalCheckbox = document.getElementById('modal-invalid-checkbox');
    if (modalCheckbox) {
        modalCheckbox.addEventListener('change', handleModalCheckboxChange);
    }
}

// 모달 닫기
function closeModal() {
    elements.modal.style.display = 'none';
    state.selectedIssueId = null;
    
    // 이슈 목록 새로고침 (업데이트 반영)
    if (state.selectedProject) {
        loadIssues();
    }
}

// 프로젝트 생성 모달 열기
function openProjectModal() {
    console.log('=== openProjectModal 함수 시작 ===');
    console.log('현재 시간:', new Date().toISOString());
    
    if (!elements.projectModal) {
        console.error('프로젝트 모달 요소를 찾을 수 없습니다.');
        return;
    }
    
    console.log('projectModal 요소:', elements.projectModal);
    console.log('모달 현재 display 값:', window.getComputedStyle(elements.projectModal).display);
    
    elements.projectModal.style.display = 'block';
    console.log('모달 display를 block으로 설정함');
    
    // 설정 후 확인
    setTimeout(() => {
        const computedStyle = window.getComputedStyle(elements.projectModal);
        console.log('모달 설정 후 display 값:', computedStyle.display);
        console.log('모달 설정 후 visibility 값:', computedStyle.visibility);
        console.log('모달 설정 후 opacity 값:', computedStyle.opacity);
        console.log('모달 설정 후 z-index 값:', computedStyle.zIndex);
        console.log('모달 요소의 offsetWidth:', elements.projectModal.offsetWidth);
        console.log('모달 요소의 offsetHeight:', elements.projectModal.offsetHeight);
    }, 50);
    
    document.body.style.overflow = 'hidden';
    console.log('body overflow를 hidden으로 설정함');
    
    if (elements.projectUrlInput) {
        elements.projectUrlInput.value = '';
        elements.projectUrlInput.classList.remove('input-error');
    }
    if (elements.projectModalMessage) {
        elements.projectModalMessage.style.display = 'none';
    }
    
    // 포커스 설정 (약간의 지연을 두어 모달이 완전히 표시된 후 포커스)
    if (elements.projectUrlInput) {
        setTimeout(() => {
            elements.projectUrlInput.focus();
            console.log('projectUrlInput에 포커스 설정함');
        }, 100);
    }
    
    console.log('=== openProjectModal 함수 종료 ===');
}

// 프로젝트 생성 모달 닫기
function closeProjectModal() {
    elements.projectModal.style.display = 'none';
    document.body.style.overflow = 'auto';
}

// 프로젝트 URL 검증
function validateProjectUrl(showError = true) {
    const url = elements.projectUrlInput.value.trim();
    
    if (!url) {
        if (showError) {
            elements.projectUrlInput.classList.add('input-error');
            showProjectModalMessage('프로젝트 URL을 입력해주세요.', 'error');
        }
        return false;
    }
    
    const urlPattern = /^https?:\/\/github\.com\/[\w\-\.]+\/[\w\-\.]+/;
    if (!urlPattern.test(url)) {
        if (showError) {
            elements.projectUrlInput.classList.add('input-error');
            showProjectModalMessage('올바른 GitHub URL 형식이 아닙니다. (예: https://github.com/owner/repo)', 'error');
        }
        return false;
    }
    
    elements.projectUrlInput.classList.remove('input-error');
    return true;
}

// 프로젝트 URL 에러 메시지 제거
function clearProjectUrlError() {
    elements.projectUrlInput.classList.remove('input-error');
    const message = elements.projectModalMessage.textContent;
    if (message && message.includes('GitHub URL')) {
        elements.projectModalMessage.style.display = 'none';
    }
}

// 이메일 입력/검증 로직은 collector API 전환으로 더 이상 사용하지 않습니다.

// 프로젝트 생성 제출 핸들러
async function handleProjectSubmit() {
    const url = elements.projectUrlInput.value.trim();

    // URL 형식 검사 (UI 피드백은 유지)
    if (!validateProjectUrl(true)) {
        return;
    }
    
    // 로딩 상태 표시
    elements.projectSubmitBtn.disabled = true;
    elements.projectSubmitBtn.textContent = '생성 중...';
    showProjectModalMessage('프로젝트를 생성하는 중입니다...', 'info');

    try {
        // 데이터 수집 전용 서버(collector-api)의 /api/collect 엔드포인트 호출
        // collector/docker-compose.yml 기준: 호스트 포트 18002 -> 컨테이너 8000
        const response = await fetch('http://192.168.10.1:18002/api/collect', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ project_url: url })
        });

        if (!response.ok) {
            const errorText = await response.text().catch(() => '');
            throw new Error(`데이터 수집 API 호출 실패: ${response.status} ${errorText || ''}`);
        }

        const result = await response.json().catch(() => null);
        console.log('데이터 수집 API 응답:', result);

        showProjectModalMessage(
            '프로젝트 생성 요청이 완료되었습니다. 잠시 후 대시보드에서 결과를 확인할 수 있습니다.',
            'success'
        );

        // 필요하다면 일정 시간 후 모달 닫기 및 프로젝트 목록 새로고침
        setTimeout(() => {
            closeProjectModal();
            // 데이터 수집이 끝난 뒤 대시보드에 반영되도록 목록을 다시 불러옵니다.
            loadProjects().catch((err) => {
                console.error('프로젝트 목록 새로고침 중 오류:', err);
            });
        }, 2000);
    } catch (error) {
        console.error('프로젝트 데이터 수집 요청 중 오류:', error);
        showProjectModalMessage('프로젝트 데이터 수집 중 오류가 발생했습니다: ' + error.message, 'error');
    } finally {
        elements.projectSubmitBtn.disabled = false;
        elements.projectSubmitBtn.textContent = '생성';
    }
}

// 프로젝트 모달 메시지 표시
function showProjectModalMessage(message, type) {
    elements.projectModalMessage.textContent = message;
    elements.projectModalMessage.className = `modal-message ${type}`;
    elements.projectModalMessage.style.display = 'block';
}

// 모달 내부 체크박스 변경 핸들러
async function handleModalCheckboxChange(event) {
    const newValue = event.target.checked;
    const messageDiv = document.getElementById('modal-update-message');
    
    // 이전 값과 동일하면 업데이트하지 않음
    if (newValue === state.selectedIssueInvalid) {
        return;
    }
    
    // 로딩 표시
    if (messageDiv) {
        messageDiv.textContent = '업데이트 중...';
        messageDiv.className = 'modal-message info';
    }
    
    try {
        const response = await fetch(`${API_BASE_URL}/issues/${state.selectedIssueId}/invalid`, {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ is_invalid: newValue })
        });
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ detail: '업데이트에 실패했습니다' }));
            throw new Error(errorData.detail || '업데이트에 실패했습니다');
        }
        
        const result = await response.json();
        state.selectedIssueInvalid = newValue;
        
        // 성공 메시지 표시
        if (messageDiv) {
            messageDiv.textContent = '✅ 업데이트 완료';
            messageDiv.className = 'modal-message success';
        }
        
        // 2초 후 메시지 제거
        setTimeout(() => {
            if (messageDiv) {
                messageDiv.textContent = '';
                messageDiv.className = 'modal-message';
            }
        }, 2000);
        
    } catch (error) {
        // 에러 발생 시 체크박스 원래 상태로 복원
        event.target.checked = state.selectedIssueInvalid;
        
        // 에러 메시지 표시
        if (messageDiv) {
            messageDiv.textContent = `❌ 오류: ${error.message}`;
            messageDiv.className = 'modal-message error';
        }
        
        console.error('체크박스 업데이트 오류:', error);
    }
}


// GitHub URL 입력 핸들러
function handleGithubUrlInput() {
    const url = elements.githubUrlInput.value.trim();
    let isValid = false;
    
    // URL 정규화
    let normalizedUrl = url;
    if (normalizedUrl.startsWith('github.com/')) {
        normalizedUrl = 'https://' + normalizedUrl;
    } else if (normalizedUrl.startsWith('http://github.com/')) {
        normalizedUrl = normalizedUrl.replace('http://', 'https://', 1);
    }
    
    // GitHub URL 검증
    if (normalizedUrl.startsWith('https://github.com/')) {
        const urlParts = normalizedUrl.replace(/\/$/, '').split('/');
        isValid = urlParts.length >= 5 && urlParts[3] && urlParts[4];
    }
    
    elements.processBtn.disabled = !isValid;
    
    if (url && !isValid) {
        showProcessMessage('⚠️ GitHub 주소만 입력할 수 있습니다.\n예: https://github.com/apache/airflow', 'error');
    } else {
        elements.processMessage.textContent = '';
        elements.processMessage.className = 'message';
    }
}

// 프로젝트 처리 핸들러
async function handleProcessClick() {
    let url = elements.githubUrlInput.value.trim();
    
    // URL 정규화
    if (url.startsWith('github.com/')) {
        url = 'https://' + url;
    } else if (url.startsWith('http://github.com/')) {
        url = url.replace('http://', 'https://', 1);
    }
    
    elements.processBtn.disabled = true;
    showProcessMessage('작업을 시작하는 중...', 'info');
    
    try {
        const response = await fetch('/api/process', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ project_url: url, email: null })
        });
        
        if (!response.ok) {
            const errorText = await response.text();
            throw new Error(`API 호출 실패: ${response.status} - ${errorText}`);
        }
        
        const result = await response.json();
        showProcessMessage(`✅ ${result.message || '작업이 시작되었습니다!'}\n💡 작업은 백그라운드에서 진행됩니다. 완료되면 대시보드에 결과가 표시됩니다.`, 'success');
        elements.githubUrlInput.value = '';
        
        // 프로젝트 목록 새로고침
        setTimeout(() => {
            loadProjects();
        }, 2000);
    } catch (error) {
        showProcessMessage(`❌ 오류 발생: ${error.message}`, 'error');
    } finally {
        elements.processBtn.disabled = false;
    }
}

// 대시보드 제목 업데이트
function updateDashboardTitle() {
    if (state.selectedProject) {
        elements.dashboardTitleText.innerHTML = `<span class="project-name-highlight">${escapeHtml(state.selectedProject)}</span> 이슈 분석 대시보드`;
    } else {
        elements.dashboardTitleText.textContent = 'GitHub 이슈 분석 대시보드';
    }
}

// 정보 메시지 업데이트
function updateInfoMessage() {
    if (state.selectedProject) {
        elements.infoMessage.style.display = 'none';
    } else {
        elements.infoMessage.style.display = 'block';
    }
}

// 프로세스 메시지 표시
function showProcessMessage(message, type) {
    elements.processMessage.textContent = message;
    elements.processMessage.className = `message ${type}`;
}

// 에러 메시지 표시
function showError(message) {
    elements.errorMessage.textContent = message;
    elements.errorMessage.style.display = 'block';
}

// HTML 이스케이프
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

