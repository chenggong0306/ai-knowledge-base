import React, { useState, useRef, useEffect } from 'react';
import { Input, Button, List, Avatar, Select, Empty, message, Modal } from 'antd';
import { SendOutlined, UserOutlined, RobotOutlined } from '@ant-design/icons';
import { useSearchParams } from 'react-router-dom';
import { knowledgeBaseApi, documentApi, chatApi, conversationApi } from '../../services/api';
import type { KnowledgeBase, Document } from '../../services/api';
import './index.css';

interface SourceInfo {
  source: string;
  content: string;
  score: number;
}

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  sources?: SourceInfo[];  // 改为存储完整信息
  isLoading?: boolean;
}

const ChatPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [loading, setLoading] = useState(false);
  const [selectedKb, setSelectedKb] = useState<string>('');
  const [selectedDoc, setSelectedDoc] = useState<string>('');
  const [knowledgeBases, setKnowledgeBases] = useState<{ value: string; label: string }[]>([]);
  const [documents, setDocuments] = useState<{ value: string; label: string }[]>([]);
  const [previewVisible, setPreviewVisible] = useState(false);
  const [previewContent, setPreviewContent] = useState<SourceInfo | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // 加载知识库列表
  useEffect(() => {
    loadKnowledgeBases();
  }, []);

  // 从 URL 参数加载历史对话
  useEffect(() => {
    const convId = searchParams.get('conv');
    if (convId && !isLoadingHistory) {
      loadConversation(convId);
    }
  }, [searchParams]);

  const loadConversation = async (convId: string) => {
    setIsLoadingHistory(true);
    try {
      const conv = await conversationApi.get(convId);
      const msgs = await conversationApi.getMessages(convId);

      // 设置对话 ID
      setConversationId(convId);

      // 设置知识库
      if (conv.knowledge_base_id) {
        setSelectedKb(conv.knowledge_base_id);
      }

      // 转换消息格式
      const chatMessages: ChatMessage[] = msgs.map(m => ({
        id: m.id,
        role: m.role as 'user' | 'assistant',
        content: m.content,
        timestamp: new Date(m.created_at),
        sources: m.sources ? JSON.parse(m.sources) : undefined
      }));
      setMessages(chatMessages);
    } catch (err) {
      console.error('加载对话失败:', err);
      message.error('加载对话失败');
    } finally {
      setIsLoadingHistory(false);
    }
  };

  // 当知识库变化时加载文档列表
  useEffect(() => {
    if (selectedKb) {
      loadDocuments(selectedKb);
    } else {
      setDocuments([]);
      setSelectedDoc('');
    }
  }, [selectedKb]);

  // 处理知识库切换
  const handleKbChange = (value: string) => {
    // 清除 URL 参数
    setSearchParams({});
    setSelectedKb(value);
    setConversationId(null);
    setMessages([]);
  };

  const loadKnowledgeBases = async () => {
    try {
      const data = await knowledgeBaseApi.list();
      const options = data.map((kb: KnowledgeBase) => ({ value: kb.id, label: kb.name }));
      setKnowledgeBases(options);
      if (options.length > 0 && !selectedKb) {
        setSelectedKb(options[0].value);
      }
    } catch (err) {
      console.error('加载知识库失败:', err);
    }
  };

  const loadDocuments = async (kbId: string) => {
    try {
      const data = await documentApi.list(kbId);
      const completedDocs = data.filter((doc: Document) => doc.status === 'completed');
      const options = completedDocs.map((doc: Document) => ({ value: doc.id, label: doc.name }));
      setDocuments(options);
      setSelectedDoc('');  // 重置文档选择
    } catch (err) {
      console.error('加载文档列表失败:', err);
    }
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (!inputValue.trim() || !selectedKb) {
      if (!selectedKb) message.warning('请先选择知识库');
      return;
    }

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: inputValue,
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    const question = inputValue;
    setInputValue('');
    setLoading(true);

    // 获取当前知识库名称
    const currentKbName = knowledgeBases.find(kb => kb.value === selectedKb)?.label || '';

    // 如果没有对话ID，创建新对话
    let currentConvId = conversationId;
    if (!currentConvId) {
      try {
        const conv = await conversationApi.create({
          title: question.slice(0, 50) + (question.length > 50 ? '...' : ''),
          knowledge_base_id: selectedKb,
          knowledge_base_name: currentKbName
        });
        currentConvId = conv.id;
        setConversationId(conv.id);
      } catch (err) {
        console.error('创建对话失败:', err);
      }
    }

    // 保存用户消息到数据库
    if (currentConvId) {
      try {
        await conversationApi.addMessage(currentConvId, {
          role: 'user',
          content: question
        });
      } catch (err) {
        console.error('保存用户消息失败:', err);
      }
    }

    // 创建一个空的助手消息，用于流式更新
    const assistantMessageId = (Date.now() + 1).toString();
    let currentContent = '';
    let currentSources: SourceInfo[] = [];

    const assistantMessage: ChatMessage = {
      id: assistantMessageId,
      role: 'assistant',
      content: '',
      timestamp: new Date(),
      sources: [],
      isLoading: true,
    };
    setMessages(prev => [...prev, assistantMessage]);

    // 构建历史对话
    const history = messages.map(m => ({ role: m.role, content: m.content }));

    // 调用流式API
    await chatApi.sendStream(
      question,
      selectedKb,
      history,
      selectedDoc || undefined,
      // onSources: 收到引用来源（在回答之后）
      (sources) => {
        currentSources = sources.map(s => ({
          source: s.source,
          content: s.content,
          score: s.score || 0
        }));
        setMessages(prev =>
          prev.map(m =>
            m.id === assistantMessageId ? { ...m, sources: currentSources } : m
          )
        );
      },
      // onContent: 收到新的内容块
      (content) => {
        currentContent += content;
        setMessages(prev =>
          prev.map(m =>
            m.id === assistantMessageId ? { ...m, content: currentContent, isLoading: false } : m
          )
        );
      },
      // onDone: 流结束
      async () => {
        setLoading(false);
        // 保存助手消息到数据库
        if (currentConvId && currentContent) {
          try {
            await conversationApi.addMessage(currentConvId, {
              role: 'assistant',
              content: currentContent,
              sources: currentSources.length > 0 ? JSON.stringify(currentSources) : undefined
            });
          } catch (err) {
            console.error('保存助手消息失败:', err);
          }
        }
      },
      // onError: 错误处理
      (error) => {
        message.error(error.message || '请求失败');
        setMessages(prev =>
          prev.map(m =>
            m.id === assistantMessageId ? { ...m, isLoading: false } : m
          )
        );
        setLoading(false);
      }
    );
  };

  // 预览引用内容
  const handlePreview = (source: SourceInfo) => {
    setPreviewContent(source);
    setPreviewVisible(true);
  };

  // 渲染带引用标记的内容
  const renderContentWithCitations = (content: string, sources: SourceInfo[] | undefined) => {
    if (!sources || sources.length === 0) {
      return <div className="message-text">{content}</div>;
    }

    // 将[1]、[2]等标记转换为可点击的链接
    const parts = content.split(/(\[\d+\])/g);
    return (
      <div className="message-text">
        {parts.map((part, index) => {
          const match = part.match(/\[(\d+)\]/);
          if (match) {
            const refNum = parseInt(match[1], 10);
            const sourceIndex = refNum - 1;
            if (sourceIndex >= 0 && sourceIndex < sources.length) {
              return (
                <sup
                  key={index}
                  className="citation-mark"
                  onClick={() => handlePreview(sources[sourceIndex])}
                >
                  [{refNum}]
                </sup>
              );
            }
          }
          return <span key={index}>{part}</span>;
        })}
      </div>
    );
  };

  return (
    <div className="chat-container">
      <div className="chat-header">
        <Select
          value={selectedKb}
          onChange={handleKbChange}
          options={knowledgeBases}
          style={{ width: 200 }}
          placeholder="选择知识库"
        />
        <Select
          value={selectedDoc}
          onChange={setSelectedDoc}
          options={[{ value: '', label: '全部文档' }, ...documents]}
          style={{ width: 200, marginLeft: 12 }}
          placeholder="选择文档（可选）"
          allowClear
        />
      </div>
      
      <div className="chat-messages">
        {messages.length === 0 ? (
          <Empty 
            description="开始与知识库对话" 
            style={{ marginTop: 100 }}
          />
        ) : (
          <List
            dataSource={messages}
            renderItem={(msg) => (
              <List.Item className={`message-item ${msg.role}`}>
                <div className="message-wrapper">
                  <Avatar
                    icon={msg.role === 'user' ? <UserOutlined /> : <RobotOutlined />}
                    style={{
                      backgroundColor: msg.role === 'user' ? '#1890ff' : '#52c41a'
                    }}
                  />
                  <div className="message-content">
                    {msg.isLoading ? (
                      <div className="typing-indicator">
                        <span className="dot"></span>
                        <span className="dot"></span>
                        <span className="dot"></span>
                      </div>
                    ) : (
                      renderContentWithCitations(msg.content, msg.sources)
                    )}
                    {msg.sources && msg.sources.length > 0 && !msg.isLoading && (
                      <div className="message-sources">
                        <span>参考来源：</span>
                        {msg.sources.map((source, idx) => (
                          <span
                            key={idx}
                            className="source-tag clickable"
                            onClick={() => handlePreview(source)}
                          >
                            [{idx + 1}] {source.source}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </List.Item>
            )}
          />
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input">
        <Input.TextArea
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          placeholder="输入您的问题..."
          autoSize={{ minRows: 1, maxRows: 4 }}
          onPressEnter={(e) => {
            if (!e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
        />
        <Button
          type="primary"
          icon={<SendOutlined />}
          onClick={handleSend}
          loading={loading}
        >
          发送
        </Button>
      </div>

      {/* 引用预览弹窗 */}
      <Modal
        title={previewContent?.source || '引用内容'}
        open={previewVisible}
        onCancel={() => setPreviewVisible(false)}
        footer={null}
        width={600}
      >
        <div className="preview-content">
          {previewContent?.content}
        </div>
      </Modal>
    </div>
  );
};

export default ChatPage;

