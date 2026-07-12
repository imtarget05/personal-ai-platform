/**
 * Harness Bridge — TypeScript integration bridge for Harness Agent Orchestrator.
 *
 * Connects Harness (standalone) to the Personal AI Platform via Kafka + RabbitMQ.
 */

import { Kafka, Producer, Consumer, EachMessagePayload } from 'kafkajs';
import { Connection, Channel, connect as amqpConnect } from 'amqplib';

interface TaskMessage {
  intent: string;
  prompt: string;
  session_id?: string;
  metadata?: Record<string, any>;
}

interface ResultMessage {
  request_id: string;
  intent: string;
  success: boolean;
  final_output: string;
  latency_sec: number;
}

export class HarnessBridge {
  private kafka: Kafka;
  private producer: Producer | null = null;
  private consumer: Consumer | null = null;
  private rabbitmq: Connection | null = null;
  private channel: Channel | null = null;

  constructor(
    private kafkaBrokers: string[] = ['kafka:29092'],
    private rabbitmqUrl: string = 'amqp://user:password@rabbitmq:5672'
  ) {
    this.kafka = new Kafka({ brokers: this.kafkaBrokers });
  }

  async connect(): Promise<void> {
    this.producer = this.kafka.producer();
    await this.producer.connect();

    // RabbitMQ connection
    try {
      this.rabbitmq = await amqpConnect(this.rabbitmqUrl);
      this.channel = await this.rabbitmq.createChannel();
      await this.channel.assertQueue('harness.tasks', { durable: true });
      await this.channel.assertQueue('harness.results', { durable: true });
    } catch (e) {
      console.warn('[HarnessBridge] RabbitMQ connection failed:', e);
    }
  }

  async disconnect(): Promise<void> {
    if (this.producer) await this.producer.disconnect();
    if (this.consumer) await this.consumer.disconnect();
    if (this.rabbitmq) await this.rabbitmq.close();
  }

  /**
   * Forward a task from Harness to the Platform Orchestrator via Kafka.
   */
  async forwardToOrchestrator(task: TaskMessage): Promise<void> {
    if (!this.producer) {
      throw new Error('Producer not connected. Call connect() first.');
    }
    await this.producer.send({
      topic: 'orchestrator.tasks',
      messages: [{ value: JSON.stringify(task) }],
    });
  }

  /**
   * Subscribe to results from the Platform Orchestrator.
   */
  async subscribeToResults(
    callback: (result: ResultMessage) => void | Promise<void>
  ): Promise<void> {
    this.consumer = this.kafka.consumer({ groupId: 'harness-consumers' });
    await this.consumer.connect();
    await this.consumer.subscribe({ topic: 'orchestrator.results' });
    await this.consumer.run({
      eachMessage: async (payload: EachMessagePayload) => {
        const result: ResultMessage = JSON.parse(payload.message.value?.toString() || '{}');
        await callback(result);
      },
    });
  }

  /**
   * Send task via RabbitMQ (fallback when Kafka is down).
   */
  async sendTaskRabbitMQ(task: TaskMessage): Promise<boolean> {
    if (!this.channel) return false;
    try {
      this.channel.sendToQueue(
        'harness.tasks',
        Buffer.from(JSON.stringify(task)),
        { persistent: true }
      );
      return true;
    } catch (e) {
      console.error('[HarnessBridge] RabbitMQ send failed:', e);
      return false;
    }
  }

  /**
   * Consume results from RabbitMQ.
   */
  async consumeResultsRabbitMQ(
    callback: (result: ResultMessage) => void | Promise<void>
  ): Promise<void> {
    if (!this.channel) return;
    await this.channel.consume('harness.results', async (msg) => {
      if (msg) {
        const result: ResultMessage = JSON.parse(msg.content.toString());
        await callback(result);
        this.channel?.ack(msg);
      }
    });
  }
}
