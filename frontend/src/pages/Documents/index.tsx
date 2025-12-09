import React, { useState, useEffect } from 'react';
import {
  Table, Button, Upload, Space, Tag, Popconfirm, message,
  Card, Typography, Select, Progress, Spin, Modal
} from 'antd';
import {
  UploadOutlined, DeleteOutlined, FileTextOutlined,
  FilePdfOutlined, FileWordOutlined, FileExcelOutlined, EyeOutlined
} from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import type { UploadProps } from 'antd';
import { documentApi, knowledgeBaseApi } from '../../services/api';
import type { Document as DocType, KnowledgeBase } from '../../services/api';

const { Title } = Typography;

interface DocumentRow {
  id: string;
  name: string;
  type: string;
  size: string;
  knowledgeBase: string;
  knowledgeBaseId: string;
  status: 'processing' | 'completed' | 'failed';
  progress: number;
  uploadedAt: string;
}

const DocumentsPage: React.FC = () => {
  const [selectedKb, setSelectedKb] = useState<string>('all');
  const [data, setData] = useState<DocumentRow[]>([]);
  const [knowledgeBases, setKnowledgeBases] = useState<{ value: string; label: string }[]>([]);
  const [loading, setLoading] = useState(false);
  const [previewVisible, setPreviewVisible] = useState(false);
  const [previewContent, setPreviewContent] = useState<{ name: string; content: string } | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  useEffect(() => {
    loadKnowledgeBases();
    loadData();
  }, []);

  useEffect(() => {
    loadData();
  }, [selectedKb]);

  // 轮询更新：当有文档正在处理时，每3秒刷新一次状态
  useEffect(() => {
    const hasProcessing = data.some(doc => doc.status === 'processing');
    if (!hasProcessing) return;

    const timer = setInterval(() => {
      loadData();
    }, 3000);

    return () => clearInterval(timer);
  }, [data, selectedKb]);

  const loadKnowledgeBases = async () => {
    try {
      const result = await knowledgeBaseApi.list();
      const options = [
        { value: 'all', label: '全部知识库' },
        ...result.map((kb: KnowledgeBase) => ({ value: kb.id, label: kb.name }))
      ];
      setKnowledgeBases(options);
    } catch (err) {
      console.error('加载知识库失败:', err);
    }
  };

  const loadData = async () => {
    setLoading(true);
    try {
      const kbId = selectedKb === 'all' ? undefined : selectedKb;
      const result = await documentApi.list(kbId);
      setData(result.map((doc: DocType) => ({
        id: doc.id,
        name: doc.name,
        type: doc.file_type.replace('.', ''),
        size: doc.size,
        knowledgeBase: doc.knowledge_base_name,
        knowledgeBaseId: doc.knowledge_base_id,
        status: doc.status,
        progress: doc.progress,
        uploadedAt: doc.uploaded_at.replace('T', ' ').substring(0, 16),
      })));
    } catch (err: any) {
      message.error(err.message || '加载失败');
    } finally {
      setLoading(false);
    }
  };

  const fileIconMap = {
    pdf: <FilePdfOutlined style={{ color: '#ff4d4f', fontSize: 20 }} />,
    docx: <FileWordOutlined style={{ color: '#1890ff', fontSize: 20 }} />,
    xlsx: <FileExcelOutlined style={{ color: '#52c41a', fontSize: 20 }} />,
    txt: <FileTextOutlined style={{ color: '#666', fontSize: 20 }} />,
    md: <FileTextOutlined style={{ color: '#666', fontSize: 20 }} />,
  };

  const statusMap = {
    processing: { color: 'processing', text: '处理中' },
    completed: { color: 'success', text: '已完成' },
    failed: { color: 'error', text: '失败' },
  };

  const columns: ColumnsType<DocumentRow> = [
    {
      title: '文件名', dataIndex: 'name', key: 'name',
      render: (name, record) => (
        <Space>{(fileIconMap as any)[record.type] || <FileTextOutlined style={{ fontSize: 20 }} />}<span>{name}</span></Space>
      ),
    },
    { title: '大小', dataIndex: 'size', key: 'size', width: 100 },
    { title: '所属知识库', dataIndex: 'knowledgeBase', key: 'knowledgeBase', width: 120 },
    {
      title: '处理状态', dataIndex: 'status', key: 'status', width: 150,
      render: (status: keyof typeof statusMap, record) => (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, width: '100%' }}>
          <Tag color={statusMap[status].color}>{statusMap[status].text}</Tag>
          {status === 'processing' && <Progress percent={record.progress} size="small" />}
        </div>
      ),
    },
    { title: '上传时间', dataIndex: 'uploadedAt', key: 'uploadedAt', width: 160 },
    {
      title: '操作', key: 'action', width: 160,
      render: (_, record) => (
        <Space size="small">
          <Button
            type="link"
            size="small"
            icon={<EyeOutlined />}
            onClick={() => handlePreview(record.id)}
            disabled={record.status !== 'completed'}
          >
            预览
          </Button>
          <Popconfirm title="确定删除此文档？" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const handlePreview = async (id: string) => {
    setPreviewLoading(true);
    setPreviewVisible(true);
    try {
      const result = await documentApi.preview(id);
      setPreviewContent({ name: result.name, content: result.content });
    } catch (err: any) {
      message.error(err.message || '预览失败');
      setPreviewVisible(false);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await documentApi.delete(id);
      message.success('删除成功');
      loadData();
    } catch (err: any) {
      message.error(err.message || '删除失败');
    }
  };

  const uploadProps: UploadProps = {
    name: 'file',
    multiple: true,
    accept: '.pdf,.docx,.doc,.xlsx,.xls,.txt,.md',
    showUploadList: false,
    beforeUpload: async (file) => {
      // 检查是否选择了知识库
      const uploadKbId = selectedKb === 'all' ? knowledgeBases[1]?.value : selectedKb;
      if (!uploadKbId) {
        message.warning('请先创建知识库');
        return false;
      }

      try {
        await documentApi.upload(file, uploadKbId);
        message.success(`${file.name} 上传成功`);
        loadData();
      } catch (err: any) {
        message.error(err.message || '上传失败');
      }
      return false;
    },
  };

  return (
    <Card>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Title level={4} style={{ margin: 0 }}>文档管理</Title>
        <Space>
          <Select value={selectedKb} onChange={setSelectedKb} options={knowledgeBases} style={{ width: 150 }} />
          <Upload {...uploadProps}><Button type="primary" icon={<UploadOutlined />}>上传文档</Button></Upload>
        </Space>
      </div>
      <Spin spinning={loading}>
        <Table columns={columns} dataSource={data} rowKey="id" />
      </Spin>

      <Modal
        title={previewContent?.name || '文档预览'}
        open={previewVisible}
        onCancel={() => {
          setPreviewVisible(false);
          setPreviewContent(null);
        }}
        footer={null}
        width={800}
      >
        <Spin spinning={previewLoading}>
          <div style={{
            maxHeight: '60vh',
            overflow: 'auto',
            whiteSpace: 'pre-wrap',
            lineHeight: 1.8,
            padding: 16,
            background: '#fafafa',
            borderRadius: 4,
            fontFamily: 'monospace'
          }}>
            {previewContent?.content || '加载中...'}
          </div>
        </Spin>
      </Modal>
    </Card>
  );
};

export default DocumentsPage;

