<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">婚庆策划执行平台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">策划师、新人、供应商三方协作完成婚礼方案的提案设计、预算审核、流程编排和现场执行调度，确保每个环节按时落地。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "婚礼方案", path: "/proposal" }, { label: "场地面审", path: "/venue" }, { label: "供应商报价", path: "/vendor_quote" }, { label: "比价候选", path: "/procurement" }, { label: "流程彩排", path: "/runway" }, { label: "费用管控", path: "/cost_control" }, { label: "宾客名册", path: "/guest_list" }, { label: "仪式流程", path: "/ceremony_flow" }, { label: "餐饮桌次", path: "/catering" }, { label: "布置工程", path: "/decoration" }, { label: "礼服试穿", path: "/dress_fitting" }, { label: "妆发造型", path: "/makeup" }, { label: "摄影录像", path: "/photo_video" }, { label: "演出节目", path: "/entertainment" }, { label: "婚车调度", path: "/transport" }, { label: "应急预案", path: "/emergency" }, { label: "排期统筹", path: "/rehearsal_schedule" }, { label: "合同管理", path: "/contract" }, { label: "善后收尾", path: "/post_wedding" }]
</script>
