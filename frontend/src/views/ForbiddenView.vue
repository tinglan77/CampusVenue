<template>
  <section class="forbidden-page">
    <el-result
      icon="warning"
      title="没有访问权限"
      sub-title="当前账号是普通用户。管理员页面和接口只允许 ADMIN 角色访问。"
    >
      <template #extra>
        <el-button type="primary" @click="$router.replace('/')">
          返回工作台
        </el-button>
      </template>
    </el-result>
  </section>
</template>

<style scoped>
.forbidden-page {
  display: grid;
  min-height: 460px;
  background: #fff;
  border: 1px solid #e4ebf4;
  border-radius: 22px;
  place-items: center;
}
</style>

