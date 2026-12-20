<template>
  <div class="time-range">
    <el-select
      :model-value="modelValue.type"
      :size="size"
      :disabled="disabled"
      class="time-range__select"
      @update:model-value="onTypeChange"
    >
      <el-option v-for="option in OPTIONS" :key="option.value" :label="option.label" :value="option.value" />
    </el-select>
    <el-date-picker
      v-if="modelValue.type === 'custom'"
      v-model="dateRange"
      type="daterange"
      value-format="YYYY-MM-DD"
      range-separator="至"
      start-placeholder="开始日期"
      end-placeholder="结束日期"
      :size="size"
      :disabled="disabled"
      class="time-range__dates"
    />
  </div>
</template>

<script setup>
import { computed } from 'vue'

// 检索时间范围：一个月内 / 半年内 / 一年内 / 自定义起止时间
const OPTIONS = [
  { value: 'one_month', label: '一个月内' },
  { value: 'half_year', label: '半年内' },
  { value: 'one_year', label: '一年内' },
  { value: 'custom', label: '自定义起止时间' }
]

const props = defineProps({
  modelValue: { type: Object, required: true },
  size: { type: String, default: 'default' },
  disabled: { type: Boolean, default: false }
})
const emit = defineEmits(['update:modelValue'])

const update = (patch) => emit('update:modelValue', { ...props.modelValue, ...patch })

const onTypeChange = (value) => update({ type: value })

const dateRange = computed({
  get: () =>
    props.modelValue.start_date && props.modelValue.end_date
      ? [props.modelValue.start_date, props.modelValue.end_date]
      : null,
  set: (value) => update({ start_date: value?.[0] || '', end_date: value?.[1] || '' })
})
</script>

<style scoped>
.time-range {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.time-range__select {
  width: 150px;
}

.time-range__dates {
  width: 260px;
}
</style>
