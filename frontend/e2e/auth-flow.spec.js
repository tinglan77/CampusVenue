import { expect, test } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const STUDENT_USERNAME = 'e2e_student'
const STUDENT_PASSWORD = 'E2E-Student-Password-2026!'
const SECOND_USERNAME = 'e2e_second_student'
const SECOND_PASSWORD = 'E2E-Second-User-Password-2026!'
const ADMIN_USERNAME = 'e2e_admin'
const ADMIN_PASSWORD = 'E2E-Only-Admin-Password-2026!'
const CATEGORY_NAME = 'E2E分类'
const FACILITY_NAME = 'E2E投影仪'
const VENUE_NAME = 'E2E 场地'
const UPDATED_VENUE_NAME = 'E2E 场地（已更新）'
const RESERVATION_PURPOSE = 'E2E 预约测试'
const COMPLETION_PURPOSE = 'E2E 完成评价流程'
const backendDir = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../backend',
)
const backendPython = path.join(backendDir, '.venv', 'Scripts', 'python.exe')

function markCompletionReservationPast() {
  execFileSync(
    backendPython,
    ['tests/e2e_support.py', 'make-approved-past'],
    {
      cwd: backendDir,
      env: { ...process.env, DB_NAME: 'campus_venue_test' },
      stdio: 'pipe',
    },
  )
}

function campusDate(daysAhead) {
  const target = new Date(Date.now() + daysAhead * 24 * 60 * 60 * 1000)
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(target)
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]))
  return `${values.year}-${values.month}-${values.day}`
}

async function chooseOption(page, dialog, comboboxName, optionText) {
  await dialog
    .locator('.el-form-item')
    .filter({ hasText: comboboxName })
    .locator('.el-select__wrapper')
    .click()
  await page
    .locator('.el-select-dropdown__item:visible')
    .filter({ hasText: optionText })
    .last()
    .click()
}

async function loginOnPage(page, username, password) {
  await page.goto('/login')
  await page.getByPlaceholder('请输入用户名').fill(username)
  await page.getByPlaceholder('请输入密码').fill(password)
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)
}

async function logoutOnPage(page) {
  await page.getByRole('button', { name: '退出登录' }).click()
  await expect(page).toHaveURL(/\/login$/)
}

async function openBookingForVenue(page, venueName) {
  await page.goto('/venues')
  await page.getByPlaceholder('搜索场地名称或位置').fill(venueName)
  await page.getByRole('button', { name: '搜索', exact: true }).click()
  const card = page.locator('.venue-card').filter({ hasText: venueName })
  await expect(card).toBeVisible()
  await card.getByRole('button', { name: '立即预约' }).click()
  await expect(page.getByRole('heading', { name: '提交场地预约' })).toBeVisible()
}

async function fillBookingFields(page, date, startTime, endTime, purpose) {
  const availabilityResponse = page.waitForResponse(
    (response) =>
      response.url().includes(`/availability?date=${date}`) &&
      response.request().method() === 'GET',
  )
  await page.locator('input[type="date"]').fill(date)
  const response = await availabilityResponse
  expect(response.status()).toBe(200)
  await page.locator('input[type="time"]').nth(0).fill(startTime)
  await page.locator('input[type="time"]').nth(1).fill(endTime)
  await page
    .locator('.el-form-item')
    .filter({ hasText: '使用人数' })
    .locator('input')
    .fill('10')
  await page.getByPlaceholder('请说明课程、会议或活动用途').fill(purpose)
  return response.json()
}

async function submitBooking(page, expectedStatus) {
  const responsePromise = page.waitForResponse(
    (response) =>
      response.url().includes('/reservations') &&
      response.request().method() === 'POST' &&
      !response.url().includes('/cancel'),
  )
  await page.getByRole('button', { name: '提交预约' }).click()
  const response = await responsePromise
  expect(response.status()).toBe(expectedStatus)
  return response
}

async function chooseReviewStatus(page, label) {
  await page.locator('.filter-card .el-select__wrapper').first().click()
  await page
    .locator('.el-select-dropdown__item:visible')
    .filter({ hasText: label })
    .last()
    .click()
  const responsePromise = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/admin/reservations?') &&
      response.request().method() === 'GET',
  )
  await page.getByRole('button', { name: '查询', exact: true }).click()
  expect((await responsePromise).status()).toBe(200)
}

test('ordinary user registers, logs in, refreshes, is denied admin, and logs out', async ({
  page,
}) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/login\?redirect=/)

  await page.getByRole('link', { name: '立即注册' }).click()
  await expect(page).toHaveURL(/\/register$/)

  await page.getByPlaceholder('3～50 个字符').fill(STUDENT_USERNAME)
  await page.getByPlaceholder('选填').first().fill('E2E 学生')
  await page.getByPlaceholder('至少 8 个字符').fill(STUDENT_PASSWORD)
  await page.getByPlaceholder('再次输入密码').fill(STUDENT_PASSWORD)
  await page.getByRole('button', { name: '创建账号' }).click()

  await expect(page).toHaveURL(/\/login\?/)
  await expect(page.getByText('注册成功，请使用新账号登录')).toBeVisible()
  await page.getByPlaceholder('请输入密码').fill(STUDENT_PASSWORD)
  await page.getByRole('button', { name: '登录', exact: true }).click()

  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByRole('heading', { name: '你好，E2E 学生' })).toBeVisible()
  await expect(page.getByText('普通用户').first()).toBeVisible()

  await page.reload()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByRole('heading', { name: '你好，E2E 学生' })).toBeVisible()

  const adminApiStatus = await page.evaluate(async () => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const response = await fetch('/api/v1/admin/dashboard', {
      headers: { Authorization: `Bearer ${token}` },
    })
    return response.status
  })
  expect(adminApiStatus).toBe(403)

  await page.goto('/admin')
  await expect(page).toHaveURL(/\/forbidden$/)
  await expect(page.getByText('没有访问权限')).toBeVisible()

  await page.getByRole('button', { name: '退出登录' }).click()
  await expect(page).toHaveURL(/\/login$/)
  expect(
    await page.evaluate(() =>
      window.localStorage.getItem('campus_venue_access_token'),
    ),
  ).toBeNull()

  await page.goto('/')
  await expect(page).toHaveURL(/\/login\?redirect=/)
})

test('admin logs in, refreshes, and passes the real admin API and page', async ({
  page,
}) => {
  await page.goto('/login')
  await page.getByPlaceholder('请输入用户名').fill(ADMIN_USERNAME)
  await page.getByPlaceholder('请输入密码').fill(ADMIN_PASSWORD)

  const loginResponsePromise = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/auth/login') &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: '登录', exact: true }).click()
  const loginResponse = await loginResponsePromise
  expect(loginResponse.status()).toBe(200)

  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByText('管理员').first()).toBeVisible()
  await expect(
    page.getByRole('link', { name: '工作台', exact: true }),
  ).toHaveClass(/router-link-exact-active/)
  await expect(page.getByRole('button', { name: '管理员模式' })).toBeVisible()
  await expect(
    page.getByRole('navigation', { name: '用户导航' }).getByRole('link', { name: '用户管理' }),
  ).toHaveCount(0)

  const dashboardResponsePromise = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/admin/statistics/overview') &&
      response.request().method() === 'GET',
  )
  await page.getByRole('button', { name: '管理员模式' }).click()
  const dashboardResponse = await dashboardResponsePromise

  expect(dashboardResponse.status()).toBe(200)
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByRole('heading', { name: '运营仪表盘' })).toBeVisible()
  await expect(page.getByRole('button', { name: '返回用户模式' })).toBeVisible()
  await expect(page.getByRole('link', { name: '运营概览' })).toBeVisible()
  await expect(page.getByRole('link', { name: '用户管理' })).toBeVisible()
  await expect(
    page.getByRole('navigation', { name: '管理员导航' }).getByRole('link', { name: '工作台' }),
  ).toHaveCount(0)

  await page.reload()
  await expect(page.getByRole('heading', { name: '运营仪表盘' })).toBeVisible()
  await expect(page.getByRole('button', { name: '返回用户模式' })).toBeVisible()

  await page.goto('/admin/categories')
  await page.getByRole('button', { name: '新增分类' }).click()
  let dialog = page.getByRole('dialog', { name: '新增分类' })
  await dialog.getByPlaceholder('请输入分类名称').fill(CATEGORY_NAME)
  await dialog.getByPlaceholder('请输入分类描述').fill('E2E 分类说明')
  await dialog.getByRole('button', { name: '保存' }).click()
  await expect(page.getByRole('cell', { name: CATEGORY_NAME })).toBeVisible()

  await page.goto('/admin/facilities')
  await page.getByRole('button', { name: '新增设施' }).click()
  dialog = page.getByRole('dialog', { name: '新增设施' })
  await dialog.getByPlaceholder('请输入设施名称').fill(FACILITY_NAME)
  await dialog.getByPlaceholder('请输入设施说明').fill('E2E 投影设备')
  await dialog.getByRole('button', { name: '保存' }).click()
  await expect(page.getByRole('cell', { name: FACILITY_NAME })).toBeVisible()

  await page.evaluate(async ({ facilityName }) => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const headers = {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    }
    const category = await fetch('/api/v1/admin/categories', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        name: 'E2E教室',
        description: 'AI 助手端到端测试教室',
        sort_order: 3,
        status: 'ACTIVE',
      }),
    }).then((response) => response.json())
    const facilityPage = await fetch(
      `/api/v1/admin/facilities?keyword=${encodeURIComponent(facilityName)}`,
      { headers },
    ).then((response) => response.json())
    await fetch('/api/v1/admin/venues', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        category_id: category.id,
        name: 'E2E 场地 AI教室',
        location: 'E2E 智能楼 301',
        capacity: 40,
        description: '供 AI 助手真实检索使用的教室',
        image_url: null,
        status: 'OPEN',
        open_time: '08:00:00',
        close_time: '22:00:00',
        facility_ids: [facilityPage.items[0].id],
      }),
    })
  }, { facilityName: FACILITY_NAME })

  await page.goto('/admin/venues')
  await page.getByRole('button', { name: '新增场地' }).click()
  dialog = page.getByRole('dialog', { name: '新增场地' })
  await dialog.getByPlaceholder('请输入场地名称').fill(VENUE_NAME)
  await dialog.getByPlaceholder('请输入所在位置').fill('E2E 楼一层')
  await dialog.locator('input[placeholder="请输入容纳人数"]').fill('45')
  await chooseOption(page, dialog, '所属分类', CATEGORY_NAME)
  await chooseOption(page, dialog, '场地设施', FACILITY_NAME)
  await page.keyboard.press('Escape')
  await dialog.getByPlaceholder('请输入场地描述').fill('E2E 场地描述')
  const createVenueResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/admin/venues') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '保存' }).click()
  expect((await createVenueResponse).status()).toBe(201)
  await expect(page.getByRole('cell', { name: VENUE_NAME })).toBeVisible()

  let venueRow = page
    .getByRole('row')
    .filter({ has: page.getByRole('cell', { name: VENUE_NAME, exact: true }) })
  await venueRow.getByRole('button', { name: '编辑' }).click()
  dialog = page.getByRole('dialog', { name: '编辑场地' })
  await dialog.getByPlaceholder('请输入场地名称').fill(UPDATED_VENUE_NAME)
  const updateVenueResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/admin/venues/') &&
      response.request().method() === 'PATCH',
  )
  await dialog.getByRole('button', { name: '保存' }).click()
  expect((await updateVenueResponse).status()).toBe(200)
  await expect(
    page.getByRole('cell', { name: UPDATED_VENUE_NAME }),
  ).toBeVisible()

  venueRow = page
    .getByRole('row')
    .filter({ has: page.getByRole('cell', { name: UPDATED_VENUE_NAME, exact: true }) })
  await venueRow.getByRole('button', { name: '详情' }).click()
  dialog = page.getByRole('dialog', { name: UPDATED_VENUE_NAME })
  await expect(dialog.getByText(CATEGORY_NAME)).toBeVisible()
  await expect(dialog.getByText('45 人')).toBeVisible()
  await expect(dialog.getByText(FACILITY_NAME)).toBeVisible()
  await page.keyboard.press('Escape')

  await page.evaluate(async ({ categoryName }) => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const headers = {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    }
    const categoryPage = await fetch(
      `/api/v1/admin/categories?keyword=${encodeURIComponent(categoryName)}`,
      { headers },
    ).then((response) => response.json())
    const categoryId = categoryPage.items[0].id
    for (let index = 1; index <= 10; index += 1) {
      await fetch('/api/v1/admin/venues', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          category_id: categoryId,
          name: `E2E 场地 分页${String(index).padStart(2, '0')}`,
          location: `E2E 分页楼 ${index}`,
          capacity: 20 + index,
          description: '分页测试场地',
          image_url: null,
          status: 'OPEN',
          open_time: '08:00:00',
          close_time: '22:00:00',
          facility_ids: [],
        }),
      })
    }
  }, { categoryName: CATEGORY_NAME })

  await page.goto('/admin/venues')
  await expect(page.locator('.el-pagination__total')).toContainText('12')
  await page.locator('.el-pager li').filter({ hasText: /^2$/ }).click()
  await expect(page.locator('.el-table__body-wrapper tbody tr')).toHaveCount(2)
})

test('ordinary user browses the persisted open venue and sees resource details', async ({
  page,
}) => {
  await page.goto('/login')
  await page.getByPlaceholder('请输入用户名').fill(STUDENT_USERNAME)
  await page.getByPlaceholder('请输入密码').fill(STUDENT_PASSWORD)
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.getByRole('link', { name: '场地资源' }).click()
  await expect(page).toHaveURL(/\/venues$/)
  await page.getByPlaceholder('搜索场地名称或位置').fill('E2E 场地（已更新）')
  await page.getByRole('button', { name: '搜索', exact: true }).click()

  const venueCard = page
    .locator('.venue-card')
    .filter({ hasText: UPDATED_VENUE_NAME })
  await expect(venueCard).toBeVisible()
  await expect(venueCard.getByText(CATEGORY_NAME)).toBeVisible()
  await expect(venueCard.getByText('45 人')).toBeVisible()
  await expect(venueCard.getByText(FACILITY_NAME)).toBeVisible()

  await venueCard.getByRole('button', { name: '查看场地详情' }).click()
  const detail = page.getByRole('dialog', { name: UPDATED_VENUE_NAME })
  await expect(detail.getByText(CATEGORY_NAME)).toBeVisible()
  await expect(detail.getByText('45 人')).toBeVisible()
  await expect(detail.getByText(FACILITY_NAME)).toBeVisible()

  const adminApiStatus = await page.evaluate(async () => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const response = await fetch('/api/v1/admin/venues', {
      headers: { Authorization: `Bearer ${token}` },
    })
    return response.status
  })
  expect(adminApiStatus).toBe(403)

  await page.goto('/admin/venues')
  await expect(page).toHaveURL(/\/forbidden$/)
  await expect(page.getByText('没有访问权限')).toBeVisible()
})

test('reservation conflict and cancellation release the slot for another user', async ({
  page,
}) => {
  const reservationDate = campusDate(3)

  async function login(username, password) {
    await page.goto('/login')
    await page.getByPlaceholder('请输入用户名').fill(username)
    await page.getByPlaceholder('请输入密码').fill(password)
    await page.getByRole('button', { name: '登录', exact: true }).click()
    await expect(page).toHaveURL(/\/$/)
  }

  async function logout() {
    await page.getByRole('button', { name: '退出登录' }).click()
    await expect(page).toHaveURL(/\/login$/)
  }

  async function openReservationForm() {
    await page.goto('/venues')
    await page.getByPlaceholder('搜索场地名称或位置').fill(UPDATED_VENUE_NAME)
    await page.getByRole('button', { name: '搜索', exact: true }).click()
    const card = page
      .locator('.venue-card')
      .filter({ hasText: UPDATED_VENUE_NAME })
    await expect(card).toBeVisible()
    await card.getByRole('button', { name: '立即预约' }).click()
    await expect(page).toHaveURL(/\/venues\/\d+\/reserve$/)
    await expect(page.getByRole('heading', { name: '提交场地预约' })).toBeVisible()
  }

  async function chooseSlot(purpose) {
    const availabilityResponse = page.waitForResponse(
      (response) =>
        response.url().includes('/availability?date=') &&
        response.request().method() === 'GET',
    )
    await page.locator('input[type="date"]').fill(reservationDate)
    expect((await availabilityResponse).status()).toBe(200)
    await page.locator('input[type="time"]').nth(0).fill('09:00')
    await page.locator('input[type="time"]').nth(1).fill('10:00')
    await page
      .locator('.el-form-item')
      .filter({ hasText: '使用人数' })
      .locator('input')
      .fill('10')
    await page.getByPlaceholder('请说明课程、会议或活动用途').fill(purpose)
  }

  await login(STUDENT_USERNAME, STUDENT_PASSWORD)
  await openReservationForm()
  await chooseSlot(RESERVATION_PURPOSE)
  await expect(
    page.locator('.availability-card').getByText('08:00—22:00'),
  ).toBeVisible()

  const createResponsePromise = page.waitForResponse(
    (response) =>
      response.url().includes('/reservations') &&
      response.request().method() === 'POST' &&
      !response.url().includes('/cancel'),
  )
  await page.getByRole('button', { name: '提交预约' }).click()
  expect((await createResponsePromise).status()).toBe(201)
  await expect(page.getByText('预约提交成功')).toBeVisible()
  await expect(page.getByText('待审核', { exact: true })).toBeVisible()

  await page.getByRole('button', { name: '查看我的预约' }).click()
  await expect(page).toHaveURL(/\/my-reservations$/)
  const myRow = page.getByRole('row').filter({ hasText: RESERVATION_PURPOSE })
  await expect(myRow).toBeVisible()
  await expect(myRow.getByText('待审核')).toBeVisible()

  await logout()
  await login(SECOND_USERNAME, SECOND_PASSWORD)
  const staleAvailabilityPattern = '**/availability?date=*'
  await page.route(staleAvailabilityPattern, async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        venue_id: 1,
        date: reservationDate,
        open_time: '08:00:00',
        close_time: '22:00:00',
        occupied: [],
        available: [
          {
            start_at: `${reservationDate}T08:00:00+08:00`,
            end_at: `${reservationDate}T22:00:00+08:00`,
          },
        ],
      }),
    })
  })
  await openReservationForm()
  await chooseSlot('E2E 冲突预约')
  const conflictResponsePromise = page.waitForResponse(
    (response) =>
      response.url().includes('/reservations') &&
      response.request().method() === 'POST' &&
      !response.url().includes('/cancel'),
  )
  await page.getByRole('button', { name: '提交预约' }).click()
  expect((await conflictResponsePromise).status()).toBe(409)
  await expect(
    page.getByText('该场地在所选时段已被预约，请重新选择'),
  ).toBeVisible()
  await page.unroute(staleAvailabilityPattern)

  await logout()
  await login(STUDENT_USERNAME, STUDENT_PASSWORD)
  await page.goto('/my-reservations')
  const cancellableRow = page
    .getByRole('row')
    .filter({ hasText: RESERVATION_PURPOSE })
  await cancellableRow.getByRole('button', { name: '取消预约' }).click()
  const cancelDialog = page.getByRole('dialog', { name: '取消预约' })
  await cancelDialog.getByRole('textbox').fill('E2E 行程调整')
  const cancelResponsePromise = page.waitForResponse(
    (response) =>
      response.url().includes('/cancel') &&
      response.request().method() === 'POST',
  )
  await cancelDialog.getByRole('button', { name: '确认取消' }).click()
  expect((await cancelResponsePromise).status()).toBe(200)
  await expect(
    page.getByRole('row').filter({ hasText: RESERVATION_PURPOSE }).getByText('已取消'),
  ).toBeVisible()

  await logout()
  await login(SECOND_USERNAME, SECOND_PASSWORD)
  await openReservationForm()
  const refreshedAvailability = page.waitForResponse(
    (response) =>
      response.url().includes(`/availability?date=${reservationDate}`) &&
      response.request().method() === 'GET',
  )
  await page.locator('input[type="date"]').fill(reservationDate)
  expect((await refreshedAvailability).status()).toBe(200)
  await expect(
    page.locator('.availability-card').getByText('08:00—22:00'),
  ).toBeVisible()
  await expect(page.locator('.availability-card').getByText('当天暂无占用')).toBeVisible()
  await page.locator('input[type="time"]').nth(0).fill('09:00')
  await page.locator('input[type="time"]').nth(1).fill('10:00')
  await page
    .locator('.el-form-item')
    .filter({ hasText: '使用人数' })
    .locator('input')
    .fill('10')
  await page.getByPlaceholder('请说明课程、会议或活动用途').fill('E2E 取消后预约')

  const secondCreatePromise = page.waitForResponse(
    (response) =>
      response.url().includes('/reservations') &&
      response.request().method() === 'POST' &&
      !response.url().includes('/cancel'),
  )
  await page.getByRole('button', { name: '提交预约' }).click()
  expect((await secondCreatePromise).status()).toBe(201)
  await expect(page.getByText('预约提交成功')).toBeVisible()
  await page.getByRole('button', { name: '查看我的预约' }).click()
  await expect(page.getByText('E2E 取消后预约')).toBeVisible()
})

test('admin approves a pending reservation and the owner sees the decision', async ({
  page,
}) => {
  const approvalDate = campusDate(4)
  const purpose = 'E2E 批准流程'

  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await openBookingForVenue(page, UPDATED_VENUE_NAME)
  await fillBookingFields(page, approvalDate, '09:00', '10:00', purpose)
  await submitBooking(page, 201)
  await expect(page.getByText('预约提交成功')).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  await page.goto('/admin/reservations')
  await expect(page.getByRole('heading', { name: '预约审核' })).toBeVisible()
  await page.getByPlaceholder('搜索账号、姓名、学号或场地').fill(STUDENT_USERNAME)
  const searchResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/admin/reservations?') &&
      response.request().method() === 'GET',
  )
  await page.getByRole('button', { name: '查询', exact: true }).click()
  expect((await searchResponse).status()).toBe(200)

  let row = page.getByRole('row').filter({ hasText: purpose })
  await expect(row).toBeVisible()
  await row.getByRole('button', { name: '查看', exact: true }).click()
  let dialog = page.getByRole('dialog', { name: '预约审核详情' })
  await expect(dialog.getByText('E2E 学生')).toBeVisible()
  await expect(dialog.getByText(UPDATED_VENUE_NAME)).toBeVisible()
  await expect(dialog.getByText('10 人')).toBeVisible()
  await page.keyboard.press('Escape')

  row = page.getByRole('row').filter({ hasText: purpose })
  await row.getByRole('button', { name: '批准', exact: true }).click()
  dialog = page.getByRole('dialog', { name: '批准预约' })
  await dialog.getByPlaceholder('审核意见（选填）').fill('E2E 审核通过意见')
  const approveResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/approve') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '确认批准' }).click()
  expect((await approveResponse).status()).toBe(200)
  await expect(page.getByText('预约已批准')).toBeVisible()

  await chooseReviewStatus(page, '已通过')
  await expect(
    page.getByRole('row').filter({ hasText: purpose }).getByText('已通过'),
  ).toBeVisible()

  await logoutOnPage(page)
  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await page.goto('/my-reservations')
  row = page.getByRole('row').filter({ hasText: purpose })
  await expect(row.getByText('已通过')).toBeVisible()
  await row.getByRole('button', { name: '详情' }).click()
  dialog = page.getByRole('dialog', { name: '预约详情' })
  await expect(dialog.getByText('E2E 审核通过意见')).toBeVisible()
})

test('admin rejects another booking, releases its slot, and a different user rebooks', async ({
  page,
}) => {
  const rejectionDate = campusDate(4)
  const rejectedPurpose = 'E2E 拒绝流程'
  const rejectionReason = 'E2E 审核拒绝原因'

  await loginOnPage(page, SECOND_USERNAME, SECOND_PASSWORD)
  await openBookingForVenue(page, UPDATED_VENUE_NAME)
  const initialAvailability = await fillBookingFields(
    page,
    rejectionDate,
    '11:00',
    '12:00',
    rejectedPurpose,
  )
  expect(
    initialAvailability.occupied.some(
      (interval) =>
        interval.start_at === `${rejectionDate}T11:00:00+08:00` &&
        interval.end_at === `${rejectionDate}T12:00:00+08:00`,
    ),
  ).toBe(false)
  await submitBooking(page, 201)
  await expect(page.getByText('预约提交成功')).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  await page.goto('/admin/reservations')
  await page
    .getByPlaceholder('搜索账号、姓名、学号或场地')
    .fill(SECOND_USERNAME)
  await page.getByRole('button', { name: '查询', exact: true }).click()
  let row = page.getByRole('row').filter({ hasText: rejectedPurpose })
  await expect(row).toBeVisible()
  await row.getByRole('button', { name: '拒绝', exact: true }).click()
  let dialog = page.getByRole('dialog', { name: '拒绝预约' })
  await dialog.getByRole('button', { name: '确认拒绝' }).click()
  await expect(dialog.getByText('拒绝预约必须填写明确的拒绝原因')).toBeVisible()
  await dialog.getByPlaceholder('请填写拒绝原因').fill(rejectionReason)
  const rejectResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/reject') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '确认拒绝' }).click()
  expect((await rejectResponse).status()).toBe(200)
  await expect(page.getByText('预约已拒绝，时段已释放')).toBeVisible()

  await chooseReviewStatus(page, '已拒绝')
  row = page.getByRole('row').filter({ hasText: rejectedPurpose })
  await expect(row.getByText('已拒绝')).toBeVisible()

  await logoutOnPage(page)
  await loginOnPage(page, SECOND_USERNAME, SECOND_PASSWORD)
  await page.goto('/my-reservations')
  row = page.getByRole('row').filter({ hasText: rejectedPurpose })
  await expect(row.getByText('已拒绝')).toBeVisible()
  await row.getByRole('button', { name: '详情' }).click()
  dialog = page.getByRole('dialog', { name: '预约详情' })
  await expect(dialog.getByText(rejectionReason)).toBeVisible()
  await page.keyboard.press('Escape')

  await logoutOnPage(page)
  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await openBookingForVenue(page, UPDATED_VENUE_NAME)
  const restoredAvailability = await fillBookingFields(
    page,
    rejectionDate,
    '11:00',
    '12:00',
    'E2E 拒绝后重约',
  )
  expect(
    restoredAvailability.occupied.some(
      (interval) =>
        interval.start_at === `${rejectionDate}T11:00:00+08:00` &&
        interval.end_at === `${rejectionDate}T12:00:00+08:00`,
    ),
  ).toBe(false)
  await expect(
    page.locator('.availability-card').getByText('10:00—22:00'),
  ).toBeVisible()
  await submitBooking(page, 201)
  await expect(page.getByText('预约提交成功')).toBeVisible()
})

test('admin disables and re-enables a user while the old token is rejected', async ({
  page,
}) => {
  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  const oldToken = await page.evaluate(() =>
    window.localStorage.getItem('campus_venue_access_token'),
  )
  expect(oldToken).toBeTruthy()
  await logoutOnPage(page)

  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  await page.goto('/admin/users')
  await page
    .getByPlaceholder('搜索用户名、姓名或学号')
    .fill(STUDENT_USERNAME)
  const searchResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/admin/users?') &&
      response.request().method() === 'GET',
  )
  await page.getByRole('button', { name: '查询', exact: true }).click()
  expect((await searchResponse).status()).toBe(200)

  let row = page.getByRole('row').filter({ hasText: STUDENT_USERNAME })
  await row.getByRole('button', { name: '停用', exact: true }).click()
  let confirmDialog = page.getByRole('dialog', { name: '停用用户' })
  await expect(confirmDialog.getByText('不会删除或自动取消预约')).toBeVisible()
  const disableResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/status') &&
      response.request().method() === 'PATCH',
  )
  await confirmDialog.getByRole('button', { name: '确认停用' }).click()
  expect((await disableResponse).status()).toBe(200)
  await expect(row.getByText('停用', { exact: true })).toBeVisible()

  const oldTokenStatus = await page.evaluate(async (token) => {
    const response = await fetch('/api/v1/auth/me', {
      headers: { Authorization: `Bearer ${token}` },
    })
    return response.status
  }, oldToken)
  expect(oldTokenStatus).toBe(401)

  row = page.getByRole('row').filter({ hasText: STUDENT_USERNAME })
  await row.getByRole('button', { name: '启用', exact: true }).click()
  confirmDialog = page.getByRole('dialog', { name: '启用用户' })
  const enableResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/status') &&
      response.request().method() === 'PATCH',
  )
  await confirmDialog.getByRole('button', { name: '确认启用' }).click()
  expect((await enableResponse).status()).toBe(200)
  await expect(row.getByText('启用', { exact: true })).toBeVisible()

  await logoutOnPage(page)
  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
})

test('notice draft is private, published detail is visible, and archived detail is hidden', async ({
  page,
}) => {
  const title = 'E2E 运营公告'
  const content = '第一段公告正文\n\n第二段 E2E 公告内容'

  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  await page.goto('/admin/notices')
  await page.getByRole('button', { name: '新建草稿' }).click()
  let dialog = page.getByRole('dialog', { name: '新建公告草稿' })
  await dialog.getByPlaceholder('请输入公告标题').fill(title)
  await dialog.getByPlaceholder('请输入公告正文，内容按纯文本展示').fill(content)
  const createResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/admin/notices') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '保存' }).click()
  const notice = await (await createResponse).json()
  expect(notice.status).toBe('DRAFT')
  await expect(page.getByRole('cell', { name: title })).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await page.goto('/notices')
  await page.getByPlaceholder('搜索公告标题').fill(title)
  await page.getByRole('button', { name: '搜索', exact: true }).click()
  await expect(page.getByRole('link', { name: new RegExp(title) })).toHaveCount(0)
  await logoutOnPage(page)

  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  await page.goto('/admin/notices')
  await page.getByRole('row').filter({ hasText: title }).getByRole('button', { name: '发布', exact: true }).click()
  dialog = page.getByRole('dialog', { name: '发布公告' })
  const publishResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/publish') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '确认发布' }).click()
  expect((await publishResponse).status()).toBe(200)
  await expect(page.getByRole('row').filter({ hasText: title }).getByText('已发布')).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await page.goto('/notices')
  await page.getByPlaceholder('搜索公告标题').fill(title)
  await page.getByRole('button', { name: '搜索', exact: true }).click()
  await page.getByRole('link', { name: new RegExp(title) }).click()
  await expect(page).toHaveURL(/\/notices\/\d+$/)
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
  await expect(page.getByText('第二段 E2E 公告内容')).toBeVisible()
  const detailUrl = page.url()
  await logoutOnPage(page)

  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  await page.goto('/admin/notices')
  await page.getByRole('row').filter({ hasText: title }).getByRole('button', { name: '归档', exact: true }).click()
  dialog = page.getByRole('dialog', { name: '归档公告' })
  const archiveResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/archive') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '确认归档' }).click()
  expect((await archiveResponse).status()).toBe(200)
  await expect(page.getByRole('row').filter({ hasText: title }).getByText('已归档')).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await page.goto(detailUrl)
  await expect(page.getByText('无法查看公告')).toBeVisible()
})

test('approved reservation completes only after ending and receives one anonymous public review', async ({
  page,
}) => {
  const completionDate = campusDate(5)

  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await openBookingForVenue(page, UPDATED_VENUE_NAME)
  await fillBookingFields(
    page,
    completionDate,
    '13:00',
    '14:00',
    COMPLETION_PURPOSE,
  )
  const createResponse = await submitBooking(page, 201)
  const reservation = await createResponse.json()
  await expect(page.getByText('预约提交成功')).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  await page.goto('/admin/reservations')
  await page.getByPlaceholder('搜索账号、姓名、学号或场地').fill(STUDENT_USERNAME)
  await page.getByRole('button', { name: '查询', exact: true }).click()
  let row = page.getByRole('row').filter({ hasText: COMPLETION_PURPOSE })
  await row.getByRole('button', { name: '批准', exact: true }).click()
  let dialog = page.getByRole('dialog', { name: '批准预约' })
  await dialog.getByPlaceholder('审核意见（选填）').fill('E2E 完成流程批准')
  const approveResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/approve') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '确认批准' }).click()
  expect((await approveResponse).status()).toBe(200)

  await chooseReviewStatus(page, '已通过')
  row = page.getByRole('row').filter({ hasText: COMPLETION_PURPOSE })
  await expect(row).toBeVisible()
  await expect(row.getByRole('button', { name: '完成', exact: true })).toHaveCount(0)
  const earlyCompleteStatus = await page.evaluate(async (reservationId) => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const response = await fetch(
      `/api/v1/admin/reservations/${reservationId}/complete`,
      {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      },
    )
    return response.status
  }, reservation.id)
  expect(earlyCompleteStatus).toBe(409)

  markCompletionReservationPast()
  await page.goto('/admin/reservations')
  await page.getByPlaceholder('搜索账号、姓名、学号或场地').fill(STUDENT_USERNAME)
  await chooseReviewStatus(page, '已通过')
  row = page.getByRole('row').filter({ hasText: COMPLETION_PURPOSE })
  await row.getByRole('button', { name: '完成', exact: true }).click()
  dialog = page.getByRole('dialog', { name: '完成预约' })
  const completeResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/complete') &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '确认完成' }).click()
  expect((await completeResponse).status()).toBe(200)
  await expect(page.getByText('预约已标记为完成')).toBeVisible()
  await chooseReviewStatus(page, '已完成')
  await expect(
    page.getByRole('row').filter({ hasText: COMPLETION_PURPOSE }).getByText('已完成'),
  ).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await page.goto('/my-reservations')
  row = page.getByRole('row').filter({ hasText: COMPLETION_PURPOSE })
  await expect(row.getByText('已完成')).toBeVisible()
  await row.getByRole('button', { name: '去评价' }).click()
  dialog = page.getByRole('dialog', { name: '评价本次场地使用' })
  await dialog
    .getByPlaceholder('分享场地环境、设施或使用体验（选填）')
    .fill('E2E 五星场地评价')
  const reviewResponsePromise = page.waitForResponse(
    (response) =>
      response.url().includes(`/reservations/${reservation.id}/review`) &&
      response.request().method() === 'POST',
  )
  await dialog.getByRole('button', { name: '提交评价' }).click()
  expect((await reviewResponsePromise).status()).toBe(201)
  await expect(page.getByText('评价已提交')).toBeVisible()
  await expect(
    page.getByRole('row').filter({ hasText: COMPLETION_PURPOSE }).getByRole('button', { name: '修改评价' }),
  ).toBeVisible()

  const duplicateReviewStatus = await page.evaluate(async (reservationId) => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const response = await fetch(
      `/api/v1/reservations/${reservationId}/review`,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ rating: 5, content: '重复评价' }),
      },
    )
    return response.status
  }, reservation.id)
  expect(duplicateReviewStatus).toBe(409)
  await logoutOnPage(page)

  await loginOnPage(page, SECOND_USERNAME, SECOND_PASSWORD)
  await openBookingForVenue(page, UPDATED_VENUE_NAME)
  await page.goto('/venues')
  await page.getByPlaceholder('搜索场地名称或位置').fill(UPDATED_VENUE_NAME)
  await page.getByRole('button', { name: '搜索', exact: true }).click()
  const venueCard = page.locator('.venue-card').filter({ hasText: UPDATED_VENUE_NAME })
  await expect(venueCard.getByText('5.0')).toBeVisible()
  await venueCard.getByRole('button', { name: '查看场地详情' }).click()
  dialog = page.getByRole('dialog', { name: UPDATED_VENUE_NAME })
  await expect(dialog.getByText('校园用户')).toBeVisible()
  await expect(dialog.getByText('E2E 五星场地评价')).toBeVisible()
  await expect(dialog.getByText(STUDENT_USERNAME)).toHaveCount(0)
  await expect(dialog.getByText('E2E 学生')).toHaveCount(0)
})

test('admin dashboard and personal statistics match real API aggregates', async ({
  page,
}) => {
  await loginOnPage(page, ADMIN_USERNAME, ADMIN_PASSWORD)
  const overview = await page.evaluate(async () => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    return fetch('/api/v1/admin/statistics/overview', {
      headers: { Authorization: `Bearer ${token}` },
    }).then((response) => response.json())
  })
  await page.goto('/admin')
  await expect(page.getByRole('heading', { name: '运营仪表盘' })).toBeVisible()
  const reservationCard = page
    .locator('.stat-grid article')
    .filter({ hasText: '预约总数' })
  await expect(reservationCard.locator('strong')).toHaveText(
    String(overview.reservations.total),
  )
  const pendingCard = page
    .locator('.stat-grid article')
    .filter({ hasText: '待审核' })
  await expect(pendingCard.locator('strong')).toHaveText(
    String(overview.reservations.pending),
  )
  await expect(page.getByText('近 12 个月预约趋势')).toBeVisible()
  await expect(page.getByText('热门场地排行')).toBeVisible()
  await expect(page.getByText('分类使用统计')).toBeVisible()
  await logoutOnPage(page)

  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  const personal = await page.evaluate(async () => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    return fetch('/api/v1/statistics/me', {
      headers: { Authorization: `Bearer ${token}` },
    }).then((response) => response.json())
  })
  await expect(page.getByText('我的预约概览')).toBeVisible()
  const totalStat = page.locator('.personal-grid div').filter({ hasText: '全部' })
  await expect(totalStat.locator('strong')).toHaveText(String(personal.total))
  const reviewedStat = page.locator('.personal-grid div').filter({ hasText: '已评价' })
  await expect(reviewedStat.locator('strong')).toHaveText(String(personal.reviewed))
})

test('mock AI clarifies requirements, recommends a real venue, drafts, and confirms only after click', async ({
  page,
}) => {
  await loginOnPage(page, STUDENT_USERNAME, STUDENT_PASSWORD)
  await page.goto('/assistant/reservation')
  await page.getByRole('button', { name: '开始新对话' }).click()

  const composer = page.getByPlaceholder(
    '描述需求，或继续修改日期、时间、人数、设施和用途',
  )
  await composer.fill('明天想找一个能容纳20人的E2E教室，需要投影仪')
  let messageResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/messages') &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: '发送', exact: true }).click()
  expect((await messageResponse).status()).toBe(200)
  await expect(page.getByText(/还需要确认/)).toBeVisible()
  await expect(page.getByText('待补充').first()).toBeVisible()

  await composer.fill('下午两点到四点，用于项目讨论')
  messageResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/messages') &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: '发送', exact: true }).click()
  expect((await messageResponse).status()).toBe(200)
  await expect(page.getByText(/找到 1 个完全匹配的场地/)).toBeVisible()
  const recommendation = page
    .locator('.recommendation-grid article')
    .filter({ hasText: 'E2E 场地 AI教室' })
  await expect(recommendation.getByText('完全匹配')).toBeVisible()
  await expect(recommendation.getByText(/可容纳 40 人/).first()).toBeVisible()
  await expect(recommendation.getByText(/投影仪/).first()).toBeVisible()

  const draftResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/draft') &&
      response.request().method() === 'POST',
  )
  await recommendation
    .getByRole('button', { name: '选择此场地生成草稿' })
    .click()
  expect((await draftResponse).status()).toBe(200)
  await expect(page.getByText('待确认预约草稿')).toBeVisible()
  await expect(page.getByText('尚未创建真实预约')).toBeVisible()

  const beforeConfirmation = await page.evaluate(async () => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const result = await fetch('/api/v1/reservations?page_size=100', {
      headers: { Authorization: `Bearer ${token}` },
    }).then((response) => response.json())
    return result.items.filter((item) => item.purpose === '项目讨论').length
  })
  expect(beforeConfirmation).toBe(0)

  const confirmResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/confirm') &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: '确认预约' }).click()
  expect((await confirmResponse).status()).toBe(200)
  await expect(page.getByText('预约提交成功')).toBeVisible()
  await expect(page.getByText(/当前状态：待审核 PENDING/)).toBeVisible()
  const persisted = await page.evaluate(async () => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const result = await fetch('/api/v1/reservations?page_size=100', {
      headers: { Authorization: `Bearer ${token}` },
    }).then((response) => response.json())
    return result.items.find((item) => item.purpose === '项目讨论')
  })
  expect(persisted.status).toBe('PENDING')
  expect(persisted.venue.name).toBe('E2E 场地 AI教室')

  await page.getByRole('button', { name: '查看我的预约' }).click()
  await expect(page).toHaveURL(/\/my-reservations$/)
  await expect(
    page.getByRole('row').filter({ hasText: '项目讨论' }).getByText('待审核'),
  ).toBeVisible()
})

test('AI draft invalidates on a real 409 conflict and unavailable UI falls back to normal booking', async ({
  page,
}) => {
  await loginOnPage(page, SECOND_USERNAME, SECOND_PASSWORD)
  await page.goto('/assistant/reservation')
  await page.getByRole('button', { name: '开始新对话' }).click()
  await page
    .getByPlaceholder('描述需求，或继续修改日期、时间、人数、设施和用途')
    .fill('明天下午四点到六点，20个人，E2E教室，有投影仪，用于AI冲突测试')
  let responsePromise = page.waitForResponse(
    (response) =>
      response.url().endsWith('/messages') &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: '发送', exact: true }).click()
  expect((await responsePromise).status()).toBe(200)
  const recommendation = page
    .locator('.recommendation-grid article')
    .filter({ hasText: 'E2E 场地 AI教室' })
  await recommendation
    .getByRole('button', { name: '选择此场地生成草稿' })
    .click()
  await expect(page.getByText('待确认预约草稿')).toBeVisible()

  const preemptStatus = await page.evaluate(async ({
    username,
    password,
  }) => {
    const bToken = window.localStorage.getItem('campus_venue_access_token')
    const conversations = await fetch(
      '/api/v1/assistant/conversations?page_size=20',
      { headers: { Authorization: `Bearer ${bToken}` } },
    ).then((response) => response.json())
    const conversationId = conversations.items[0].id
    const conversation = await fetch(
      `/api/v1/assistant/conversations/${conversationId}`,
      { headers: { Authorization: `Bearer ${bToken}` } },
    ).then((response) => response.json())
    const draft = conversation.pending_draft
    const form = new URLSearchParams({ username, password })
    const aLogin = await fetch('/api/v1/auth/login', {
      method: 'POST',
      body: form,
    }).then((response) => response.json())
    const response = await fetch(
      `/api/v1/venues/${draft.venue_id}/reservations`,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${aLogin.access_token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          start_at: draft.start_at,
          end_at: draft.end_at,
          people_count: 5,
          purpose: 'E2E 推荐后抢占',
        }),
      },
    )
    return response.status
  }, {
    username: STUDENT_USERNAME,
    password: STUDENT_PASSWORD,
  })
  expect(preemptStatus).toBe(201)

  const confirmConflict = page.waitForResponse(
    (response) =>
      response.url().endsWith('/confirm') &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: '确认预约' }).click()
  expect((await confirmConflict).status()).toBe(409)
  await expect(
    page.getByText('该场地在所选时段已被预约，请重新选择'),
  ).toBeVisible()
  await expect(page.getByText('待确认预约草稿')).toHaveCount(0)
  const bReservationCount = await page.evaluate(async () => {
    const token = window.localStorage.getItem('campus_venue_access_token')
    const result = await fetch('/api/v1/reservations?page_size=100', {
      headers: { Authorization: `Bearer ${token}` },
    }).then((response) => response.json())
    return result.items.filter((item) => item.purpose === 'AI冲突测试').length
  })
  expect(bReservationCount).toBe(0)

  await page.route('**/assistant/conversations/*/messages', async (route) => {
    const url = new URL(route.request().url())
    const parts = url.pathname.split('/')
    const conversationId = Number(parts[5])
    const now = new Date().toISOString()
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        conversation_id: conversationId,
        title: '模拟 AI 不可用',
        status: 'AI_UNAVAILABLE',
        assistant_message: 'AI 助手当前不可用，请改用普通场地预约表单。',
        messages: [
          {
            role: 'user',
            content: '触发降级',
            created_at: now,
          },
          {
            role: 'assistant',
            content: 'AI 助手当前不可用，请改用普通场地预约表单。',
            created_at: now,
          },
        ],
        extracted_requirements: null,
        missing_fields: [
          'date',
          'start_time',
          'end_time',
          'people_count',
          'purpose',
        ],
        clarification_question: null,
        recommendations: [],
        pending_draft: null,
        created_at: now,
        updated_at: now,
      }),
    })
  })
  await page.getByRole('button', { name: '新建对话' }).click()
  await page
    .getByPlaceholder('描述需求，或继续修改日期、时间、人数、设施和用途')
    .fill('触发降级')
  responsePromise = page.waitForResponse(
    (response) =>
      response.url().endsWith('/messages') &&
      response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: '发送', exact: true }).click()
  expect((await responsePromise).status()).toBe(200)
  await expect(page.getByText(/普通场地预约功能仍可正常使用/)).toBeVisible()
  await page.getByRole('button', { name: '前往普通预约' }).click()
  await expect(page).toHaveURL(/\/venues$/)
})

