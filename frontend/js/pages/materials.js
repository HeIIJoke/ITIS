import { authenticatedFetch } from "../auth.js";

export async function initMaterialsPage(userRole) {
    const isStudent = userRole === "student";
    const isAdmin = userRole === "admin";

    const toggleBtn = document.getElementById("toggle-material-form-btn");
    const cancelBtn = document.getElementById("cancel-material-btn");
    const formCard = document.getElementById("upload-material-card");
    const materialForm = document.getElementById("material-form");
    const materialsList = document.getElementById("materials-list");
    const pagination = document.getElementById("materials-pagination");

    const subjectFilter = document.getElementById("material-subject-filter");
    const typeFilter = document.getElementById("material-type-filter");
    const adminTabs = document.getElementById("admin-moderation-tabs");

    const fileInput = document.getElementById("material-file");
    const selectedFileName = document.getElementById("selected-material-name");

    if (toggleBtn) toggleBtn.hidden = !isStudent;
    if (adminTabs) adminTabs.hidden = !isAdmin;

    let currentPage = 1;
    const pageSize = 8;
    let currentStatus = "approved";
    let selectedFile = null;

    if (!materialsList) return;

    // Выбор файла (до 20 МБ)
    if (fileInput) {
        fileInput.addEventListener("change", () => {
            const file = fileInput.files.item(0);

            if (!file) return;

            if (file.size > 20 * 1024 * 1024) {
                alert("Размер файла не должен превышать 20 МБ");
                fileInput.value = "";
                selectedFile = null;
                selectedFileName.textContent = "Файл не выбран";
                return;
            }

            selectedFile = file;
            selectedFileName.textContent = file.name;
        });
    }

    await loadSubjects();

    if (subjectFilter) {
        subjectFilter.addEventListener("change", () => {
            currentPage = 1;
            loadMaterials();
        });
    }

    if (typeFilter) {
        typeFilter.addEventListener("change", () => {
            currentPage = 1;
            loadMaterials();
        });
    }

    // Вкладки модерации для админа
    if (isAdmin && adminTabs) {
        const tabButtons = adminTabs.querySelectorAll(".tab-btn");
        tabButtons.forEach((btn) => {
            btn.addEventListener("click", () => {
                tabButtons.forEach((b) => b.classList.remove("active"));
                btn.classList.add("active");

                currentStatus = btn.dataset.status;
                currentPage = 1;
                loadMaterials();
            });
        });
    }

    // Открытие и закрытие формы
    if (toggleBtn && formCard) {
        toggleBtn.addEventListener("click", (event) => {
            event.preventDefault();
            formCard.classList.toggle("hidden");
        });
    }

    if (cancelBtn && formCard) {
        cancelBtn.addEventListener("click", (event) => {
            event.preventDefault();
            formCard.classList.add("hidden");
            materialForm?.reset();
            selectedFile = null;
            if (selectedFileName) selectedFileName.textContent = "Файл не выбран";
        });
    }

    // Отправка файла студентом
    if (isStudent && materialForm) {
        materialForm.addEventListener("submit", async (event) => {
            event.preventDefault();

            const title = document.getElementById("material-title").value.trim();
            const subjectId = document.getElementById("material-subject").value;
            const workType = document.getElementById("material-type").value;
            const description = document.getElementById("material-description").value.trim();

            if (title.length < 3) {
                alert("Название работы должно содержать минимум 3 символа");
                return;
            }
            if (!subjectId) {
                alert("Выберите дисциплину");
                return;
            }
            if (!workType) {
                alert("Выберите тип работы");
                return;
            }
            if (!selectedFile) {
                alert("Прикрепите файл работы");
                return;
            }

            const formData = new FormData();
            formData.append("title", title);
            formData.append("subject_id", subjectId);
            formData.append("work_type", workType);
            formData.append("description", description);
            formData.append("file", selectedFile);

            try {
                const response = await authenticatedFetch("/api/materials", {
                    method: "POST",
                    body: formData
                });

                if (!response.ok) {
                    const error = await response.json();
                    throw new Error(error.detail || "Не удалось загрузить материал");
                }

                materialForm.reset();
                selectedFile = null;
                fileInput.value = "";
                selectedFileName.textContent = "Файл не выбран";
                formCard?.classList.add("hidden");

                alert("Файл успешно отправлен на проверку администратору!");
            } catch (error) {
                console.error("Ошибка загрузки материала:", error);
                alert(error.message || "Ошибка соединения с сервером");
            }
        });
    }

    loadMaterials();

    async function loadSubjects() {
        const subjectSelect = document.getElementById("material-subject");

        try {
            const response = await fetch("/api/materials/subjects");
            if (!response.ok) throw new Error("Не удалось загрузить дисциплины");

            const subjects = await response.json();

            subjects.forEach((subject) => {
                if (subjectSelect) {
                    const option = document.createElement("option");
                    option.value = subject.id;
                    option.textContent = subject.name;
                    subjectSelect.appendChild(option);
                }

                if (subjectFilter) {
                    const option = document.createElement("option");
                    option.value = subject.id;
                    option.textContent = subject.name;
                    subjectFilter.appendChild(option);
                }
            });
        } catch (error) {
            console.error("Ошибка загрузки дисциплин:", error);
        }
    }

    async function loadMaterials() {
        materialsList.textContent = "Загрузка материалов...";

        try {
            const params = new URLSearchParams();
            params.append("page", currentPage);
            params.append("page_size", pageSize);
            params.append("status", currentStatus);

            if (subjectFilter && subjectFilter.value) {
                params.append("subject_id", subjectFilter.value);
            }
            if (typeFilter && typeFilter.value) {
                params.append("work_type", typeFilter.value);
            }

            const fetchFn = (isAdmin && currentStatus === "pending")
                ? authenticatedFetch
                : fetch;

            const response = await fetchFn(`/api/materials?${params.toString()}`);

            if (!response.ok) {
                throw new Error("Не удалось загрузить материалы");
            }

            const data = await response.json();
            const materials = data.items;

            const pendingCountEl = document.getElementById("pending-count");
            if (isAdmin && pendingCountEl && typeof data.pending_count === "number") {
                pendingCountEl.textContent = data.pending_count > 0 ? `(${data.pending_count})` : "";
            }

            materialsList.replaceChildren();

            if (materials.length === 0) {
                materialsList.textContent = currentStatus === "pending"
                    ? "Нет материалов, ожидающих проверки."
                    : "Учебные материалы не найдены.";
                pagination.replaceChildren();
                return;
            }

            materials.forEach((item) => {
                materialsList.appendChild(createMaterialCard(item));
            });

            renderPagination(data.total_pages);
        } catch (error) {
            console.error("Ошибка загрузки материалов:", error);
            materialsList.textContent = "Не удалось загрузить учебные материалы.";
            pagination.replaceChildren();
        }
    }

    function createMaterialCard(item) {
        const card = document.createElement("article");
        card.className = "material-card";

        const info = document.createElement("div");
        info.className = "material-info";

        const meta = document.createElement("div");
        meta.className = "material-meta";

        const subjectBadge = document.createElement("span");
        subjectBadge.className = "news-category";
        subjectBadge.textContent = item.subject_name || "Общая дисциплина";

        const typeBadge = document.createElement("span");
        typeBadge.className = "material-type-badge";
        typeBadge.textContent = item.work_type;

        const date = document.createElement("span");
        date.className = "news-date";
        date.textContent = item.created_at
            ? new Date(item.created_at).toLocaleDateString("ru-RU")
            : "";

        meta.append(subjectBadge, typeBadge, date);

        const title = document.createElement("h2");
        title.className = "material-title";
        title.textContent = item.title;

        info.append(meta, title);

        if (item.description) {
            const desc = document.createElement("p");
            desc.className = "material-description";
            desc.textContent = item.description;
            info.appendChild(desc);
        }

        const footerMeta = document.createElement("div");
        footerMeta.className = "material-footer-meta";

        const fileSpan = document.createElement("span");
        fileSpan.textContent = `Файл: ${item.original_filename}`;

        const authorSpan = document.createElement("span");
        authorSpan.textContent = `Автор: ${item.author_name || "Студент"}`;

        footerMeta.append(fileSpan, authorSpan);
        info.appendChild(footerMeta);

        const actions = document.createElement("div");
        actions.className = "material-actions";

        const downloadLink = document.createElement("a");
        downloadLink.href = item.file_url;
        downloadLink.download = item.original_filename;
        downloadLink.className = "btn-download";
        downloadLink.textContent = "Скачать файл";

        actions.appendChild(downloadLink);

        if (isAdmin && currentStatus === "pending") {
            const modButtons = document.createElement("div");
            modButtons.className = "moderation-buttons";

            const approveBtn = document.createElement("button");
            approveBtn.type = "button";
            approveBtn.className = "btn-approve";
            approveBtn.textContent = "Одобрить";
            approveBtn.addEventListener("click", () => handleModerate(item.id, "approve"));

            const rejectBtn = document.createElement("button");
            rejectBtn.type = "button";
            rejectBtn.className = "btn-reject";
            rejectBtn.textContent = "Отклонить";
            rejectBtn.addEventListener("click", () => handleModerate(item.id, "reject"));

            modButtons.append(approveBtn, rejectBtn);
            actions.appendChild(modButtons);
        }

        card.append(info, actions);
        return card;
    }

    async function handleModerate(materialId, action) {
        const confirmText = action === "approve"
            ? "Одобрить и опубликовать этот материал?"
            : "Отклонить и удалить этот файл?";

        if (!confirm(confirmText)) return;

        try {
            const url = action === "approve"
                ? `/api/materials/${materialId}/approve`
                : `/api/materials/${materialId}`;
            const method = action === "approve" ? "PATCH" : "DELETE";

            const response = await authenticatedFetch(url, { method });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || "Ошибка при модерации");
            }

            await loadMaterials();
        } catch (error) {
            console.error("Ошибка модерации:", error);
            alert(error.message || "Не удалось выполнить действие");
        }
    }

    function renderPagination(totalPages) {
        pagination.replaceChildren();

        if (totalPages <= 1) return;

        const prevButton = document.createElement("button");
        prevButton.textContent = "←";
        prevButton.disabled = currentPage === 1;
        prevButton.addEventListener("click", () => {
            if (currentPage > 1) {
                currentPage--;
                loadMaterials();
            }
        });
        pagination.appendChild(prevButton);

        let pages = [];
        if (totalPages <= 7) {
            for (let i = 1; i <= totalPages; i++) pages.push(i);
        } else {
            pages.push(1);
            if (currentPage <= 3) {
                pages.push(2, 3, "...", totalPages - 2, totalPages - 1, totalPages);
            } else if (currentPage >= totalPages - 2) {
                pages.push("...", totalPages - 2, totalPages - 1, totalPages);
            } else {
                pages.push("...", currentPage - 1, currentPage, currentPage + 1, "...", totalPages);
            }
        }

        pages.forEach((page) => {
            if (page === "...") {
                const dots = document.createElement("span");
                dots.textContent = "...";
                dots.className = "pagination-dots";
                pagination.appendChild(dots);
                return;
            }

            const pageButton = document.createElement("button");
            pageButton.textContent = page;
            if (page === currentPage) pageButton.classList.add("active");

            pageButton.addEventListener("click", () => {
                currentPage = page;
                loadMaterials();
            });

            pagination.appendChild(pageButton);
        });

        const nextButton = document.createElement("button");
        nextButton.textContent = "→";
        nextButton.disabled = currentPage === totalPages;
        nextButton.addEventListener("click", () => {
            if (currentPage < totalPages) {
                currentPage++;
                loadMaterials();
            }
        });
        pagination.appendChild(nextButton);
    }
}
