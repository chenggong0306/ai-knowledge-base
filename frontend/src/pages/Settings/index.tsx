import React, { useEffect, useState } from 'react';
import { Card, Form, Input, Button, Divider, Typography, InputNumber, message, Spin } from 'antd';
import { settingsApi } from '../../services/api';

const { Title, Text } = Typography;
const { TextArea } = Input;

const SettingsPage: React.FC = () => {
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    loadSettings();
  }, []);

  const loadSettings = async () => {
    setLoading(true);
    try {
      const config = await settingsApi.get();
      form.setFieldsValue({
        llmModel: config.llm_model,
        temperature: config.temperature,
        maxTokens: config.max_tokens,
        topK: config.top_k,
        scoreThreshold: config.score_threshold,
        systemPrompt: config.system_prompt,
      });
    } catch (err: any) {
      message.error(err.message || '加载设置失败');
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    try {
      const values = await form.validateFields();
      setSaving(true);
      await settingsApi.update({
        llm_model: values.llmModel,
        temperature: values.temperature,
        max_tokens: values.maxTokens,
        top_k: values.topK,
        score_threshold: values.scoreThreshold,
        system_prompt: values.systemPrompt,
      });
      message.success('设置保存成功');
    } catch (err: any) {
      if (err.message) message.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Spin spinning={loading}>
      <div style={{ maxWidth: 800 }}>
        <Title level={4}>系统设置</Title>

        <Form form={form} layout="vertical">
          <Card title="大模型配置" style={{ marginBottom: 16 }}>
            <Form.Item name="llmModel" label="模型名称">
              <Input placeholder="deepseek-chat" />
            </Form.Item>
            <Form.Item name="temperature" label="Temperature">
              <InputNumber min={0} max={2} step={0.1} style={{ width: 200 }} />
            </Form.Item>
            <Form.Item name="maxTokens" label="最大Token数">
              <InputNumber min={100} max={8192} step={100} style={{ width: 200 }} />
            </Form.Item>
          </Card>

          <Card title="检索配置" style={{ marginBottom: 16 }}>
            <Form.Item name="topK" label="检索TopK">
              <InputNumber min={1} max={20} style={{ width: 200 }} />
              <Text type="secondary" style={{ marginLeft: 8 }}>返回最相关的文档片段数量</Text>
            </Form.Item>
            <Form.Item name="scoreThreshold" label="相似度阈值">
              <InputNumber min={0} max={1} step={0.1} style={{ width: 200 }} />
            </Form.Item>
            <Form.Item name="systemPrompt" label="系统提示词">
              <TextArea rows={4} placeholder="你是一个专业的企业知识库助手..." />
            </Form.Item>
          </Card>

          <Divider />

          <Form.Item>
            <Button type="primary" onClick={handleSave} loading={saving}>保存设置</Button>
          </Form.Item>
        </Form>
      </div>
    </Spin>
  );
};

export default SettingsPage;

