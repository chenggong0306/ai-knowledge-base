import React, { useState, useEffect } from 'react';
import {
  Table, Button, Modal, Form, Input, Space, Tag,
  Popconfirm, message, Card, Typography, Spin
} from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import { knowledgeBaseApi } from '../../services/api';
import type { KnowledgeBase } from '../../services/api';

const { Title } = Typography;
const { TextArea } = Input;

interface KnowledgeBaseRow {
  id: string;
  name: string;
  description: string;
  documentCount: number;
  status: 'active' | 'building' | 'inactive';
  createdAt: string;
  updatedAt: string;
}

const KnowledgePage: React.FC = () => {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState<KnowledgeBaseRow | null>(null);
  const [form] = Form.useForm();
  const [data, setData] = useState<KnowledgeBaseRow[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const result = await knowledgeBaseApi.list();
      setData(result.map((kb: KnowledgeBase) => ({
        id: kb.id,
        name: kb.name,
        description: kb.description || '',
        documentCount: kb.document_count,
        status: kb.status,
        createdAt: kb.created_at.split('T')[0],
        updatedAt: kb.updated_at.split('T')[0],
      })));
    } catch (err: any) {
      message.error(err.message || '加载失败');
    } finally {
      setLoading(false);
    }
  };

  const statusMap = {
    active: { color: 'green', text: '运行中' },
    building: { color: 'blue', text: '构建中' },
    inactive: { color: 'default', text: '未激活' },
  };

  const columns: ColumnsType<KnowledgeBaseRow> = [
    { title: '知识库名称', dataIndex: 'name', key: 'name', width: 150 },
    { title: '描述', dataIndex: 'description', key: 'description', ellipsis: true },
    { title: '文档数量', dataIndex: 'documentCount', key: 'documentCount', width: 100 },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (status: keyof typeof statusMap) => (
        <Tag color={statusMap[status].color}>{statusMap[status].text}</Tag>
      ),
    },
    { title: '创建时间', dataIndex: 'createdAt', key: 'createdAt', width: 120 },
    { title: '更新时间', dataIndex: 'updatedAt', key: 'updatedAt', width: 120 },
    {
      title: '操作', key: 'action', width: 180,
      render: (_, record) => (
        <Space>
          <Button type="link" icon={<EditOutlined />} onClick={() => handleEdit(record)}>编辑</Button>
          <Popconfirm title="确定删除此知识库？" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const handleEdit = (record: KnowledgeBaseRow) => {
    setEditingRecord(record);
    form.setFieldsValue(record);
    setIsModalOpen(true);
  };

  const handleDelete = async (id: string) => {
    try {
      await knowledgeBaseApi.delete(id);
      message.success('删除成功');
      loadData();
    } catch (err: any) {
      message.error(err.message || '删除失败');
    }
  };

  const handleModalOk = async () => {
    try {
      const values = await form.validateFields();
      if (editingRecord) {
        await knowledgeBaseApi.update(editingRecord.id, values);
        message.success('更新成功');
      } else {
        await knowledgeBaseApi.create(values);
        message.success('创建成功');
      }
      setIsModalOpen(false);
      form.resetFields();
      setEditingRecord(null);
      loadData();
    } catch (err: any) {
      if (err.message) message.error(err.message);
    }
  };

  return (
    <Card>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Title level={4} style={{ margin: 0 }}>知识库管理</Title>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setIsModalOpen(true)}>
          新建知识库
        </Button>
      </div>
      <Spin spinning={loading}>
        <Table columns={columns} dataSource={data} rowKey="id" />
      </Spin>
      <Modal
        title={editingRecord ? '编辑知识库' : '新建知识库'}
        open={isModalOpen}
        onOk={handleModalOk}
        onCancel={() => { setIsModalOpen(false); form.resetFields(); setEditingRecord(null); }}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="知识库名称" rules={[{ required: true, message: '请输入知识库名称' }]}>
            <Input placeholder="请输入知识库名称" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <TextArea rows={4} placeholder="请输入知识库描述" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default KnowledgePage;

