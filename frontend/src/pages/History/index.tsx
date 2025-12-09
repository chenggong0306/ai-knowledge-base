import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Modal, Space, Tag, Empty, message, Typography } from 'antd';
import { DeleteOutlined, EyeOutlined, MessageOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { conversationApi, type Conversation } from '../../services/api';
import dayjs from 'dayjs';

const { Text } = Typography;

const HistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(false);

  const loadConversations = async () => {
    setLoading(true);
    try {
      const data = await conversationApi.list();
      setConversations(data);
    } catch (error) {
      message.error('加载对话列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConversations();
  }, []);

  const handleView = (conv: Conversation) => {
    // 跳转到智能问答页面并加载历史对话
    navigate(`/chat?conv=${conv.id}`);
  };

  const handleDelete = async (id: string) => {
    Modal.confirm({
      title: '确认删除',
      content: '确定要删除这条对话记录吗？删除后无法恢复。',
      okText: '删除',
      okType: 'danger',
      cancelText: '取消',
      onOk: async () => {
        try {
          await conversationApi.delete(id);
          message.success('删除成功');
          loadConversations();
        } catch (error) {
          message.error('删除失败');
        }
      },
    });
  };

  const columns = [
    {
      title: '对话标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
      render: (text: string) => <Text strong>{text}</Text>,
    },
    {
      title: '知识库',
      dataIndex: 'knowledge_base_name',
      key: 'knowledge_base_name',
      render: (name: string | null) => name ? <Tag color="blue">{name}</Tag> : <Tag>未选择</Tag>,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (time: string) => dayjs(time).format('YYYY-MM-DD HH:mm'),
    },
    {
      title: '更新时间',
      dataIndex: 'updated_at',
      key: 'updated_at',
      width: 180,
      render: (time: string) => dayjs(time).format('YYYY-MM-DD HH:mm'),
    },
    {
      title: '操作',
      key: 'action',
      width: 180,
      render: (_: unknown, record: Conversation) => (
        <Space size="small">
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => handleView(record)}>查看</Button>
          <Button type="link" size="small" danger icon={<DeleteOutlined />} onClick={() => handleDelete(record.id)}>删除</Button>
        </Space>
      ),
    },
  ];

  return (
    <div className="history-page">
      <Card title={<><MessageOutlined /> 历史对话</>}>
        <Table
          dataSource={conversations}
          columns={columns}
          rowKey="id"
          loading={loading}
          locale={{ emptyText: <Empty description="暂无对话记录" /> }}
          pagination={{ pageSize: 10 }}
        />
      </Card>
    </div>
  );
};

export default HistoryPage;

