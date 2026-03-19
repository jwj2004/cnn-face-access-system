<template>
  <div class="admin-records-container">
    <!-- 背景层 -->
    <div class="bg-layer"></div>

    <!-- 内容卡片 -->
    <div class="card">
      <div class="header-container">
        <h2>管理员 - 近七天识别记录</h2>
        <!-- 删除了圈起来的文字行 -->

        <!-- 筛选功能 -->
        <div class="filter-group">
          <select v-model="filterStatus" class="filter-select" @change="fetchRecords">
            <option value="all">全部结果</option>
            <option value="success">识别成功</option>
            <option value="fail">识别失败</option>
          </select>
          <input
            v-model="filterUsername"
            placeholder="输入用户名筛选"
            class="filter-input"
            @keyup.enter="fetchRecords"
          >
          <button class="btn btn-sm reset-btn" @click="resetFilter">重置筛选</button>
        </div>
      </div>

      <div class="btn-group">
        <button class="btn refresh-btn" @click="fetchRecords" :disabled="loading">
          {{ loading ? "加载中..." : "刷新列表" }}
        </button>
        <!-- 批量删除按钮 -->
        <button
          class="btn btn-danger batch-delete-btn"
          @click="handleBatchDelete"
          :disabled="!selectedRecords.length || loading"
        >
          批量删除 ({{ selectedRecords.length }})
        </button>
      </div>

      <p v-if="error" class="error-tip">{{ error }}</p>

      <!-- 分页控件 -->
      <div v-if="total > 0" class="pagination">
        <button
          class="btn btn-sm page-btn"
          @click="changePage(currentPage - 1)"
          :disabled="currentPage <= 1 || loading"
        >
          上一页
        </button>
        <span class="page-info">
          第 {{ currentPage }} 页 / 共 {{ totalPages }} 页 (总计 {{ total }} 条)
        </span>
        <button
          class="btn btn-sm page-btn"
          @click="changePage(currentPage + 1)"
          :disabled="currentPage >= totalPages || loading"
        >
          下一页
        </button>
      </div>

      <table v-if="records.length" class="table">
        <thead>
          <tr>
            <!-- 复选框列 -->
            <th width="50">
              <input
                type="checkbox"
                v-model="selectAll"
                @change="handleSelectAll"
                class="select-all-checkbox"
              >
            </th>
            <th>ID</th>
            <th>用户</th>
            <th>结果</th>
            <th>置信度</th>
            <th>备注</th>
            <th>时间</th>
            <th>识别图片</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in records" :key="r.id" class="record-row" :class="{ 'row-hover': !loading }">
            <!-- 单行复选框 -->
            <td>
              <input
                type="checkbox"
                v-model="selectedRecords"
                :value="r.id"
                :disabled="loading"
                class="row-checkbox"
              >
            </td>
            <td>{{ r.id }}</td>
            <td>{{ r.username || "未知/未识别" }}</td>
            <td>
              <span
                class="badge"
                :class="r.recognized ? 'badge-success' : 'badge-fail'"
              >
                {{ r.recognized ? "识别成功" : "识别失败" }}
              </span>
            </td>
            <td>
              <span v-if="r.confidence !== null">
                {{ (r.confidence * 100).toFixed(1) }}%
              </span>
              <span v-else>-</span>
            </td>
            <!-- 备注展示 -->
            <td class="remark-cell" title="{{ r.remark || '无备注' }}">
              {{ r.remark || "无备注" }}
            </td>
            <td>{{ formatTime(r.created_at) }}</td>
            <!-- 图片预览 -->
            <td>
              <div v-if="r.image_url" class="image-preview-container">
                <img
                  :src="r.image_url"
                  alt="识别图片"
                  class="image-thumbnail"
                  @click="previewImage(r.image_url)"
                >
                <span class="preview-tip">点击预览</span>
              </div>
              <span v-else>-</span>
            </td>
            <!-- 单行操作 -->
            <td>
              <button
                class="btn btn-sm btn-danger delete-btn"
                @click="deleteRecord(r.id)"
                :disabled="loading"
              >
                删除
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="empty-tip" v-if="!error">暂无识别记录。</p>

      <!-- 图片预览弹窗 -->
      <div v-if="previewImageUrl" class="image-preview-modal" @click="closePreview">
        <div class="modal-content" @click.stop>
          <span class="close-btn" @click="closePreview">&times;</span>
          <img :src="previewImageUrl" alt="大图预览" class="preview-image">
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from "vue";
import { useRouter } from "vue-router";
// 核心修改：给导入的批量删除接口加别名 apiBatchDelete
import { getRecentRecords, deleteRecognitionRecord, batchDeleteRecords as apiBatchDelete } from "../api/http";

const router = useRouter();
const records = ref([]);
const loading = ref(false);
const error = ref("");
// 分页相关
const currentPage = ref(1);
const pageSize = ref(10);
const total = ref(0);
// 筛选相关
const filterStatus = ref("all");
const filterUsername = ref("");
// 批量选择相关
const selectedRecords = ref([]);
const selectAll = ref(false);
// 图片预览相关
const previewImageUrl = ref("");

// 计算总页数
const totalPages = computed(() => Math.ceil(total.value / pageSize.value));

// 格式化时间（优化：兼容更多时间格式）
const formatTime = (timeStr) => {
  if (!timeStr) return "-";
  try {
    const date = new Date(timeStr);
    return date.toLocaleString("zh-CN", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit"
    });
  } catch (e) {
    return timeStr;
  }
};

// 构建请求参数
const buildRequestParams = () => {
  const params = {
    page: currentPage.value,
    page_size: pageSize.value
  };
  // 筛选结果状态
  if (filterStatus.value === "success") {
    params.recognized = true;
  } else if (filterStatus.value === "fail") {
    params.recognized = false;
  }
  // 筛选用户名
  if (filterUsername.value.trim()) {
    params.username = filterUsername.value.trim();
  }
  return params;
};

// 加载记录（优化：支持分页和筛选）
async function fetchRecords() {
  error.value = "";
  loading.value = true;
  try {
    // 构建请求参数
    const params = buildRequestParams();
    // 调用接口（传递分页和筛选参数）
    const res = await getRecentRecords(params);
    console.log("[管理员页面] 接口返回数据：", res);

    // 兼容后端返回格式
    const resData = res.data || res;
    records.value = resData.results || resData || [];
    total.value = resData.count || records.value.length; // 适配分页总数

    // 重置全选和选中列表
    selectAll.value = false;
    selectedRecords.value = [];

  } catch (e) {
    console.error("[管理员页面] 加载失败：", e);
    if (e.response?.status === 401) {
      error.value = "登录已过期，请重新操作！";
      setTimeout(() => router.push("/"), 2000);
    } else if (e.response?.status === 403) {
      error.value = "当前账号不是管理员，无权限访问！";
      setTimeout(() => router.push("/face/collect"), 2000);
    } else {
      error.value = "加载失败：" + (e.message || "服务器错误");
    }
    records.value = [];
    total.value = 0;
  } finally {
    loading.value = false;
  }
}

// 切换分页
const changePage = (page) => {
  if (page < 1 || page > totalPages.value) return;
  currentPage.value = page;
  fetchRecords();
};

// 全选/取消全选
const handleSelectAll = () => {
  if (selectAll.value) {
    // 全选：收集当前页所有记录ID
    selectedRecords.value = records.value.map(item => item.id);
  } else {
    // 取消全选
    selectedRecords.value = [];
  }
};

// 重置筛选条件
const resetFilter = () => {
  filterStatus.value = "all";
  filterUsername.value = "";
  currentPage.value = 1;
  fetchRecords();
};

// 预览图片
const previewImage = (url) => {
  previewImageUrl.value = url;
};

// 关闭图片预览
const closePreview = () => {
  previewImageUrl.value = "";
};

// 删除单条记录
const deleteRecord = async (id) => {
  if (!confirm("确定要删除这条识别记录吗？删除后无法恢复！")) return;

  loading.value = true;
  try {
    await deleteRecognitionRecord(id);
    // 重新加载当前页数据
    fetchRecords();
  } catch (e) {
    console.error("删除记录失败：", e);
    error.value = "删除失败：" + (e.message || "服务器错误");
  } finally {
    loading.value = false;
  }
};

// 批量删除记录
const handleBatchDelete = async () => {
  if (selectedRecords.value.length === 0) {
    error.value = "请先选择要删除的记录！";
    return;
  }
  if (!confirm(`确定要删除选中的 ${selectedRecords.value.length} 条记录吗？删除后无法恢复！`)) return;

  loading.value = true;
  try {
    // 调用别名后的接口方法
    await apiBatchDelete(selectedRecords.value);
    // 重新加载第一页数据
    currentPage.value = 1;
    fetchRecords();
  } catch (e) {
    console.error("批量删除记录失败：", e);
    error.value = "批量删除失败：" + (e.message || "服务器错误");
  } finally {
    loading.value = false;
  }
};

// 页面加载时获取数据
onMounted(fetchRecords);
</script>

<style scoped>
/* 全局容器 - 背景图片 */
.admin-records-container {
  min-height: 100vh;
  position: relative;
  padding: 20px 0;
}

/* 背景层 */
.bg-layer {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: url('@/assets/images/login-bg.jpg') no-repeat center center;
  background-size: cover;
  opacity: 0.15; /* 背景透明度，不影响内容可读性 */
  z-index: -1;
}

/* 内容卡片 */
.card {
  max-width: 1400px;
  margin: 0 auto;
  padding: 24px;
  background: rgba(255, 255, 255, 0.95); /* 卡片半透明背景 */
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.12);
  backdrop-filter: blur(8px);
}

.header-container {
  margin-bottom: 24px;
}

/* 标题样式优化 */
h2 {
  color: #2d3748;
  font-size: 22px;
  font-weight: 600;
  margin: 0 0 16px 0;
  padding-bottom: 8px;
  border-bottom: 2px solid #e8f4f8;
}

/* 按钮组样式 */
.btn-group {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

/* 筛选组样式 */
.filter-group {
  display: flex;
  gap: 12px;
  align-items: center;
  margin: 0 0 16px 0;
  flex-wrap: wrap;
}

.filter-select {
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  min-width: 120px;
  background: #f8fafc;
  transition: border-color 0.2s;
}

.filter-select:focus {
  outline: none;
  border-color: #3182ce;
  box-shadow: 0 0 0 2px rgba(49, 130, 206, 0.1);
}

.filter-input {
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  min-width: 200px;
  background: #f8fafc;
  transition: border-color 0.2s;
}

.filter-input:focus {
  outline: none;
  border-color: #3182ce;
  box-shadow: 0 0 0 2px rgba(49, 130, 206, 0.1);
}

/* 按钮样式增强 */
.btn {
  padding: 8px 16px;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
  font-size: 14px;
  font-weight: 500;
}

/* 刷新按钮 */
.refresh-btn {
  background: #4299e1;
  color: white;
}

.refresh-btn:hover:not(:disabled) {
  background: #3182ce;
  transform: translateY(-1px);
}

/* 重置按钮 */
.reset-btn {
  background: #f7fafc;
  color: #4a5568;
  border: 1px solid #e2e8f0;
}

.reset-btn:hover {
  background: #edf2f7;
}

/* 批量删除按钮 */
.batch-delete-btn {
  background: #e53e3e;
  color: white;
}

.batch-delete-btn:hover:not(:disabled) {
  background: #c53030;
  transform: translateY(-1px);
}

.btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
  transform: none !important;
}

.btn-sm {
  padding: 4px 8px;
  font-size: 12px;
}

.btn-danger {
  background: #e53e3e;
  color: white;
}

.btn-danger:hover:not(:disabled) {
  background: #c53030;
}

/* 错误提示 */
.error-tip {
  color: #e53e3e;
  margin-top: 10px;
  padding: 8px 12px;
  background: #fef2f2;
  border-radius: 6px;
  border-left: 4px solid #e53e3e;
}

/* 空数据提示 */
.empty-tip {
  margin-top: 16px;
  color: #718096;
  text-align: center;
  padding: 30px 0;
  background: #f8fafc;
  border-radius: 6px;
}

/* 表格样式优化 */
.table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  background: white;
  border-radius: 8px;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.table th, .table td {
  padding: 12px 10px;
  border: none;
  text-align: left;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table th {
  background: #f8fafc;
  font-weight: 600;
  color: #2d3748;
  position: sticky;
  top: 0;
  border-bottom: 2px solid #e2e8f0;
}

.table tbody tr {
  border-bottom: 1px solid #f0f4f8;
}

/* 行悬停效果 */
.record-row.row-hover:hover {
  background: #f8fafc;
}

/* 复选框样式 */
.select-all-checkbox, .row-checkbox {
  width: 16px;
  height: 16px;
  cursor: pointer;
  accent-color: #4299e1;
}

/* 备注列样式 */
.remark-cell {
  max-width: 200px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: help;
  color: #4a5568;
}

/* 徽章样式 */
.badge {
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.badge-success {
  background: #c6f6d5;
  color: #22c55e;
}

.badge-fail {
  background: #fed7d7;
  color: #e53e3e;
}

/* 分页样式 */
.pagination {
  display: flex;
  align-items: center;
  gap: 12px;
  color: #4a5568;
  margin: 20px 0;
  flex-wrap: wrap;
}

.page-btn {
  background: #f7fafc;
  color: #4a5568;
  border: 1px solid #e2e8f0;
}

.page-btn:hover:not(:disabled) {
  background: #edf2f7;
}

.page-info {
  color: #2d3748;
  font-size: 14px;
}

/* 图片预览样式 */
.image-preview-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.image-thumbnail {
  width: 80px;
  height: 80px;
  object-fit: cover;
  border-radius: 6px;
  cursor: pointer;
  border: 1px solid #e2e8f0;
  transition: transform 0.2s;
}

.image-thumbnail:hover {
  transform: scale(1.05);
  border-color: #4299e1;
}

.preview-tip {
  font-size: 10px;
  color: #718096;
}

/* 图片预览弹窗 */
.image-preview-modal {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.85);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 9999;
}

.modal-content {
  position: relative;
  max-width: 90%;
  max-height: 90%;
  background: white;
  padding: 10px;
  border-radius: 8px;
}

.preview-image {
  max-width: 100%;
  max-height: 80vh;
  border-radius: 6px;
}

.close-btn {
  position: absolute;
  top: -15px;
  right: -15px;
  color: white;
  font-size: 24px;
  cursor: pointer;
  background: #e53e3e;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: flex;
  justify-content: center;
  align-items: center;
  transition: background 0.2s;
}

.close-btn:hover {
  background: #c53030;
}

/* 删除按钮样式 */
.delete-btn {
  padding: 3px 8px;
  border-radius: 4px;
}
</style>