import { NextResponse } from "next/server";
import { generateSOP } from "@/lib/claude";
import type { GenerateResponse, SOPInput } from "@/types/sop";

export async function POST(request: Request) {
  try {
    const body: SOPInput = await request.json();

    if (!body.rawDescription?.trim()) {
      return NextResponse.json<GenerateResponse>(
        { success: false, error: "Vui lòng nhập mô tả quy trình" },
        { status: 400 }
      );
    }

    if (body.rawDescription.trim().length < 20) {
      return NextResponse.json<GenerateResponse>(
        { success: false, error: "Mô tả quá ngắn. Vui lòng cung cấp thêm thông tin về quy trình." },
        { status: 400 }
      );
    }

    // Demo mode: return mock SOP if no API key
    if (!process.env.ANTHROPIC_API_KEY && !process.env.OPENROUTER_API_KEY) {
      const mockSOP = generateMockSOP(body);
      return NextResponse.json<GenerateResponse>({ success: true, sop: mockSOP });
    }

    const sop = await generateSOP(
      body.rawDescription,
      body.department,
      body.language
    );

    return NextResponse.json<GenerateResponse>({ success: true, sop });
  } catch (error) {
    console.error("Generate API error:", error);
    const message = error instanceof Error ? error.message : "Lỗi không xác định";
    return NextResponse.json<GenerateResponse>(
      { success: false, error: `Lỗi tạo SOP: ${message}` },
      { status: 500 }
    );
  }
}

// Mock SOP for demo mode (no API key needed)
function generateMockSOP(input: SOPInput) {
  const description = (input.rawDescription || "").toLowerCase();

  // 1. Template: Onboarding
  if (
    description.includes("onboarding") ||
    description.includes("nhân viên mới") ||
    description.includes("tiếp nhận")
  ) {
    return {
      title: "Quy trình onboarding nhân viên mới",
      category: "HR & Nhân sự" as const,
      tags: ["onboarding", "nhân sự", "nhân viên mới", "hội nhập"],
      department: input.department || "HR & Nhân sự",
      purpose:
        "Đảm bảo nhân viên mới được tiếp nhận, đào tạo và hòa nhập với môi trường làm việc một cách chuyên nghiệp, nhanh chóng và đầy đủ nhất.",
      scope:
        "Áp dụng cho tất cả nhân viên mới tuyển dụng và các bộ phận liên quan (HR, IT, Trưởng bộ phận).",
      owner: "Trưởng phòng Nhân sự",
      reviewDate: new Date(Date.now() + 180 * 24 * 60 * 60 * 1000)
        .toISOString()
        .split("T")[0],
      steps: [
        {
          id: 1,
          title: "Chuẩn bị trước ngày nhận việc",
          description:
            "Chuẩn bị đầy đủ cơ sở vật chất, bàn làm việc, thiết bị IT (laptop, chuột, màn hình) và thiết lập các tài khoản email, hệ thống nội bộ.",
          responsible: "Nhân viên HR / Nhân viên IT Support",
          timeEstimate: "2 ngày trước khi nhận việc",
          checklist: [
            "Chuẩn bị bàn ghế và các văn phòng phẩm cần thiết",
            "Cấp phát máy tính và cài đặt các phần mềm cơ bản",
            "Tạo tài khoản email công ty và cấp quyền truy cập hệ thống",
            "Gửi email chào mừng và hướng dẫn ngày đầu tiên đi làm",
          ],
          notes: "Đảm bảo mọi thiết bị đều hoạt động tốt trước ngày nhận việc.",
        },
        {
          id: 2,
          title: "Đón tiếp và làm thủ tục ngày đầu tiên",
          description:
            "Đón tiếp nhân viên mới tại quầy lễ tân, ký kết hợp đồng thử việc và hướng dẫn làm quen với sơ đồ văn phòng công ty.",
          responsible: "Nhân viên HR",
          timeEstimate: "1-2 giờ",
          checklist: [
            "Đón tiếp tại sảnh và hướng dẫn chỗ ngồi tạm thời",
            "Thu nhận hồ sơ cá nhân và ký kết hợp đồng thử việc/bảo mật",
            "Bàn giao máy tính, công cụ làm việc và thẻ nhân viên",
            "Dẫn đi tham quan văn phòng và giới thiệu với các phòng ban",
          ],
          notes: "Ghi hình hoặc chụp ảnh kỷ niệm ngày đầu đi làm nếu có thể.",
        },
        {
          id: 3,
          title: "Đào tạo hội nhập văn hóa & quy định",
          description:
            "Tổ chức buổi chia sẻ về lịch sử phát triển, tầm nhìn sứ mệnh, nội quy lao động và các chế độ phúc lợi của công ty.",
          responsible: "Trưởng nhóm Đào tạo HR",
          timeEstimate: "3-4 giờ",
          checklist: [
            "Trình bày slide giới thiệu tổng quan công ty và sơ đồ tổ chức",
            "Phổ biến nội quy lao động, quy định bảo mật và giờ giấc làm việc",
            "Hướng dẫn sử dụng các kênh giao tiếp nội bộ (Slack, Teams, Zalo)",
            "Giải đáp các thắc mắc về bảo hiểm, phép năm và phúc lợi",
          ],
        },
        {
          id: 4,
          title: "Bàn giao công việc và phân công Buddy",
          description:
            "Bàn giao nhân viên cho Trưởng bộ phận chuyên môn, chỉ định người hướng dẫn (Buddy) kèm cặp trong suốt thời gian thử việc.",
          responsible: "Trưởng bộ phận chuyên môn",
          timeEstimate: "1 giờ",
          checklist: [
            "Giới thiệu nhân viên mới với toàn đội ngũ chuyên môn",
            "Phân công người hướng dẫn trực tiếp (Buddy)",
            "Thiết lập mục tiêu thử việc chi tiết cho tuần đầu tiên và tháng đầu tiên",
            "Bàn giao tài liệu công việc và hướng dẫn quy trình phòng ban",
          ],
        },
        {
          id: 5,
          title: "Đánh giá hiệu quả định kỳ",
          description:
            "Thực hiện các buổi gặp mặt 1-1 hàng tuần và cuối tháng để kiểm tra tiến độ thích nghi và hiệu quả công việc.",
          responsible: "Trưởng bộ phận / Nhân viên HR",
          timeEstimate: "30 phút mỗi tuần",
          checklist: [
            "Lên lịch họp đánh giá hàng tuần giữa Quản lý - Buddy - Nhân viên",
            "Ghi nhận phản hồi về những khó khăn nhân viên gặp phải",
            "Điều chỉnh khối lượng công việc và tiến độ đào tạo nếu cần",
            "Chuẩn bị form đánh giá kết thúc thời gian thử việc",
          ],
        },
      ],
      risks: [
        "Thiết bị IT chưa chuẩn bị kịp dẫn đến lãng phí thời gian ngày đầu tiên",
        "Buddy không sát sao làm nhân viên mới cảm thấy cô lập, nhanh nản chí",
        "Mục tiêu thử việc mơ hồ dẫn đến đánh giá không khách quan sau 2 tháng",
      ],
      references: [
        "Sổ tay nhân viên v3.0",
        "Chính sách bảo mật thông tin nội bộ",
        "Quy chế tuyển dụng và đào tạo công ty",
      ],
      version: "1.0",
      createdAt: new Date().toISOString(),
      status: "Draft" as const,
    };
  }

  // 2. Template: Budget Approval
  if (
    description.includes("phê duyệt") ||
    description.includes("ngân sách") ||
    description.includes("chi phí")
  ) {
    return {
      title: "Quy trình phê duyệt đề xuất ngân sách phát sinh",
      category: "Tài chính" as const,
      tags: ["ngân sách", "phê duyệt", "tài chính", "chi phí"],
      department: input.department || "Tài chính & Kế toán",
      purpose:
        "Chuẩn hóa quy trình đề xuất, xem xét và phê duyệt các khoản chi phí phát sinh ngoài ngân sách định kỳ nhằm quản lý dòng tiền hiệu quả.",
      scope:
        "Áp dụng cho tất cả các bộ phận có nhu cầu đề xuất chi phí phát sinh ngoài dự toán năm.",
      owner: "Trưởng phòng Tài chính - Kế toán",
      reviewDate: new Date(Date.now() + 180 * 24 * 60 * 60 * 1000)
        .toISOString()
        .split("T")[0],
      steps: [
        {
          id: 1,
          title: "Lập đề xuất ngân sách phát sinh",
          description:
            "Nhân viên có nhu cầu chi tiêu lập tờ trình đề xuất ngân sách, mô tả rõ lý do, hiệu quả mang lại và đính kèm báo giá từ các nhà cung cấp.",
          responsible: "Nhân viên đề xuất",
          timeEstimate: "1-2 ngày",
          checklist: [
            "Tải mẫu tờ trình đề xuất ngân sách mới nhất",
            "Thu thập ít nhất 3 báo giá cạnh tranh đối với khoản chi trên 20 triệu",
            "Viết phần giải trình lý do và hiệu quả đầu tư chi tiết",
            "Trình ký Trưởng bộ phận trực tiếp duyệt cấp 1",
          ],
        },
        {
          id: 2,
          title: "Trưởng bộ phận phê duyệt cấp 1",
          description:
            "Trưởng bộ phận xem xét tính cần thiết, tính hợp lý của khoản chi và tính phù hợp với định hướng phát triển của bộ phận.",
          responsible: "Trưởng bộ phận đề xuất",
          timeEstimate: "4 giờ làm việc",
          checklist: [
            "Đối chiếu đề xuất với kế hoạch hành động của bộ phận",
            "Kiểm tra tính đầy đủ của tài liệu đi kèm (báo giá, hợp đồng nháp)",
            "Quyết định phê duyệt duyệt cấp 1 hoặc yêu cầu bổ sung thông tin",
            "Chuyển hồ sơ đề xuất sang bộ phận Kế toán kiểm soát",
          ],
        },
        {
          id: 3,
          title: "Kế toán kiểm soát & Thẩm định",
          description:
            "Bộ phận Kế toán kiểm tra tính hợp lệ của chứng từ, rà soát hạn mức ngân sách còn lại của phòng ban và đưa ra ý kiến chuyên môn.",
          responsible: "Kế toán trưởng / Kiểm soát viên tài chính",
          timeEstimate: "1 ngày làm việc",
          checklist: [
            "Kiểm tra hóa đơn, báo giá và tính chính xác về mặt số liệu",
            "Tra cứu ngân sách còn lại của bộ phận đề xuất trên hệ thống ERP",
            "Đánh giá rủi ro tài chính và ghi ý kiến thẩm định vào tờ trình",
            "Trình hồ sơ lên Giám đốc tài chính (CFO) hoặc Ban giám đốc",
          ],
          notes: "Nếu ngân sách bộ phận đã hết, phải ghi rõ cảnh báo vượt hạn mức.",
        },
        {
          id: 4,
          title: "Ban giám đốc phê duyệt tối cao",
          description:
            "CFO hoặc Tổng giám đốc xem xét tờ trình và đưa ra quyết định phê duyệt cuối cùng dựa trên hạn mức thẩm quyền quyết định chi.",
          responsible: "Giám đốc tài chính / Tổng giám đốc",
          timeEstimate: "1-2 ngày làm việc",
          checklist: [
            "Xem xét ý kiến thẩm định của bộ phận Kế toán",
            "Đánh giá mức độ khẩn cấp và tầm quan trọng của khoản chi đối với công ty",
            "Ký phê duyệt điện tử hoặc ký giấy thông qua đề xuất",
            "Chuyển trả kết quả phê duyệt về cho Kế toán và bộ phận đề xuất",
          ],
        },
        {
          id: 5,
          title: "Giải ngân và Ghi nhận kế toán",
          description:
            "Thực hiện thủ tục thanh toán cho nhà cung cấp hoặc tạm ứng cho nhân viên theo nội dung đã được duyệt và lưu trữ hồ sơ.",
          responsible: "Kế toán thanh toán / Thủ quỹ",
          timeEstimate: "1 ngày làm việc",
          checklist: [
            "Lập lệnh chuyển khoản hoặc phiếu chi tiền mặt",
            "Thực hiện giải ngân theo đúng tiến độ hợp đồng",
            "Hạch toán chi phí vào đúng tài khoản bộ phận trên phần mềm kế toán",
            "Lưu hồ sơ đề xuất bản gốc phục vụ kiểm toán",
          ],
        },
      ],
      risks: [
        "Hồ sơ thiếu báo giá hoặc tờ trình sơ sài làm kéo dài thời gian phê duyệt",
        "Chi tiêu phát sinh không được hạch toán đúng mục gây khó khăn cho việc quản lý ngân sách",
        "Giải ngân chậm trễ ảnh hưởng tới uy tín của công ty với đối tác",
      ],
      references: [
        "Quy chế tài chính và hạn mức phê duyệt chi tiêu công ty v4.0",
        "Hướng dẫn sử dụng phần mềm kế toán ERP",
        "Danh mục nhà cung cấp dịch vụ được phê duyệt sẵn",
      ],
      version: "1.0",
      createdAt: new Date().toISOString(),
      status: "Draft" as const,
    };
  }

  // 3. Template: Customer Complaint
  if (
    description.includes("khiếu nại") ||
    description.includes("khách hàng") ||
    description.includes("hài lòng") ||
    description.includes("csat")
  ) {
    return {
      title: "Quy trình giải quyết khiếu nại khách hàng",
      category: "Khách hàng" as const,
      tags: ["khiếu nại", "khách hàng", "chăm sóc khách hàng", "csat"],
      department: input.department || "Chăm sóc khách hàng",
      purpose:
        "Giải quyết nhanh chóng, thỏa đáng các khiếu nại của khách hàng về chất lượng dịch vụ hoặc sản phẩm, nâng cao chỉ số hài lòng khách hàng CSAT.",
      scope: "Áp dụng cho bộ phận CSKH, bộ phận Kỹ thuật và bộ phận Vận hành.",
      owner: "Trưởng bộ phận CSKH",
      reviewDate: new Date(Date.now() + 180 * 24 * 60 * 60 * 1000)
        .toISOString()
        .split("T")[0],
      steps: [
        {
          id: 1,
          title: "Tiếp nhận khiếu nại của khách hàng",
          description:
            "Lắng nghe tích cực, ghi nhận đầy đủ chi tiết khiếu nại qua hotline, email hoặc chat, tạo ticket trên CRM và trấn an khách hàng.",
          responsible: "Nhân viên CSKH",
          timeEstimate: "15 phút",
          checklist: [
            "Lắng nghe khách hàng không ngắt lời, thể hiện sự đồng cảm",
            "Ghi lại mã đơn hàng, thông tin liên lạc và chi tiết phản ánh của khách",
            "Tạo ticket khiếu nại trên hệ thống CRM với mức độ ưu tiên phù hợp",
            "Gửi email hoặc tin nhắn xác nhận đã nhận thông tin khiếu nại cho khách",
          ],
          notes: "Không bao giờ tranh cãi hoặc đổ lỗi cho khách hàng trong bước này.",
        },
        {
          id: 2,
          title: "Xác minh thông tin và tìm nguyên nhân",
          description:
            "Phối hợp với các phòng ban liên quan (kho, kỹ thuật, giao hàng) để làm rõ nguyên nhân phát sinh lỗi và xác định trách nhiệm.",
          responsible: "Nhân viên CSKH / Bộ phận liên quan",
          timeEstimate: "2-4 giờ làm việc",
          checklist: [
            "Kiểm tra lịch sử đơn hàng và log hệ thống",
            "Gửi yêu cầu xác minh lỗi kèm hình ảnh/video sang bộ phận liên quan",
            "Xác định nguyên nhân gốc rễ (Lỗi sản phẩm / Lỗi đóng gói / Giao chậm)",
            "Xác nhận trách nhiệm thuộc về bên nào để có cơ sở giải quyết",
          ],
        },
        {
          id: 3,
          title: "Đề xuất phương án giải quyết khiếu nại",
          description:
            "Đưa ra phương án xử lý thỏa đáng nhất dựa trên chính sách công ty: đổi hàng mới, hoàn tiền một phần/toàn bộ hoặc tặng voucher.",
          responsible: "Tổ trưởng CSKH / Trưởng bộ phận",
          timeEstimate: "1 giờ làm việc",
          checklist: [
            "Xem xét mức độ ảnh hưởng của lỗi đối với khách hàng",
            "Đề xuất phương án đền bù phù hợp (hoàn tiền, đổi trả, tặng voucher)",
            "Trình duyệt phương án nếu vượt quá thẩm quyền quyết định chi đền bù",
            "Chuẩn bị nội dung phản hồi chính thức cho khách hàng",
          ],
        },
        {
          id: 4,
          title: "Phản hồi và thống nhất với khách hàng",
          description:
            "Liên hệ trực tiếp giải thích rõ nguyên nhân (nếu cần), đề xuất phương án giải quyết và xin ý kiến thống nhất của khách hàng.",
          responsible: "Nhân viên CSKH",
          timeEstimate: "30 phút",
          checklist: [
            "Gọi điện thoại giải thích nhẹ nhàng, xin lỗi chân thành về sự cố",
            "Trình bày phương án giải quyết và đền bù đã được duyệt",
            "Thống nhất thời gian thực hiện (giao lại hàng, thời gian hoàn tiền khoản chi)",
            "Cập nhật kết quả trao đổi vào ticket CRM",
          ],
        },
        {
          id: 5,
          title: "Thực hiện đền bù và Đóng ticket",
          description:
            "Triển khai giải pháp đã thống nhất, theo dõi tiến độ đền bù, xin đánh giá hài lòng và đóng ticket khi hoàn thành.",
          responsible: "Nhân viên CSKH / Kế toán / Kho",
          timeEstimate: "1-2 ngày làm việc",
          checklist: [
            "Tạo đơn giao lại hàng mới (nếu đổi trả) và theo dõi vận đơn",
            "Gửi yêu cầu hoàn tiền sang bộ phận Kế toán (nếu hoàn tiền)",
            "Liên hệ khách hàng xác nhận đã nhận hàng mới hoặc nhận tiền thành công",
            "Khảo sát điểm hài lòng của khách (CSAT) và đóng ticket hỗ trợ",
          ],
        },
      ],
      risks: [
        "Nhân viên phản ứng tiêu cực làm leo thang căng thẳng khi khách hàng đang giận dữ",
        "Xác minh nguyên nhân chậm trễ khiến khách hàng mất kiên nhẫn và đánh giá xấu",
        "Thủ tục hoàn tiền rườm rà gây ức chế cho khách hàng",
      ],
      references: [
        "Chính sách chăm sóc khách hàng và đền bù sự cố v2.5",
        "Quy trình phối hợp liên phòng ban trong giải quyết khiếu nại",
        "Tài liệu hướng dẫn giao tiếp CSKH chuyên nghiệp",
      ],
      version: "1.0",
      createdAt: new Date().toISOString(),
      status: "Draft" as const,
    };
  }

  // 4. Template: Data Backup
  if (
    description.includes("backup") ||
    description.includes("sao lưu") ||
    description.includes("dữ liệu") ||
    description.includes("server")
  ) {
    return {
      title: "Quy trình sao lưu dữ liệu hệ thống hàng ngày",
      category: "Kỹ thuật" as const,
      tags: ["backup", "sao lưu", "dữ liệu", "IT", "an toàn thông tin"],
      department: input.department || "Kỹ thuật & IT",
      purpose:
        "Đảm bảo tất cả dữ liệu hệ thống quan trọng của doanh nghiệp được sao lưu an toàn, có khả năng phục hồi 100% khi xảy ra sự cố phần cứng hoặc an ninh mạng.",
      scope:
        "Áp dụng cho các quản trị viên hệ thống, kỹ sư DevOps và bộ phận IT vận hành.",
      owner: "Trưởng phòng IT",
      reviewDate: new Date(Date.now() + 180 * 24 * 60 * 60 * 1000)
        .toISOString()
        .split("T")[0],
      steps: [
        {
          id: 1,
          title: "Kiểm tra tài nguyên lưu trữ trước backup",
          description:
            "Kiểm tra dung lượng đĩa trống trên máy chủ backup cục bộ (NAS) và bộ lưu trữ đám mây (Cloud S3) để đảm bảo đủ dung lượng chứa file backup mới.",
          responsible: "Quản trị viên hệ thống",
          timeEstimate: "15 phút",
          checklist: [
            "Truy cập dashboard giám sát tài nguyên lưu trữ",
            "Kiểm tra dung lượng trống trên NAS (yêu cầu tối thiểu 500GB trống)",
            "Kiểm tra dung lượng Cloud Storage (AWS S3 / Google Cloud Storage)",
            "Ghi nhận và dọn dẹp các bản backup cũ hết hạn nếu dung lượng đầy",
          ],
        },
        {
          id: 2,
          title: "Thực hiện sao lưu tự động",
          description:
            "Hệ thống tự động kích hoạt script sao lưu cơ sở dữ liệu và mã nguồn lúc 23:00 hàng ngày khi lưu lượng truy cập hệ thống ở mức thấp nhất.",
          responsible: "Hệ thống tự động / Cron Job",
          timeEstimate: "30-60 phút",
          checklist: [
            "Kích hoạt cron job chạy lệnh sao lưu database (PostgreSQL/MySQL)",
            "Sao lưu thư mục chứa tệp tin tải lên (User Uploads)",
            "Thực hiện nén tệp sao lưu thành định dạng tar.gz hoặc zip kèm mã hóa",
            "Đặt tên tệp backup theo cú pháp quy chuẩn: backup_YYYYMMDD_system.tar.gz",
          ],
          notes:
            "Tuyệt đối không chạy lệnh backup thủ công trong giờ hành chính tránh nghẽn băng thông hệ thống.",
        },
        {
          id: 3,
          title: "Xác minh tính toàn vẹn bản sao lưu",
          description:
            "Kiểm tra log của script backup, tính toán mã hash MD5/SHA256 để đảm bảo tệp sao lưu không bị lỗi hoặc hỏng trong quá trình nén.",
          responsible: "Kỹ sư DevOps / Quản trị viên hệ thống",
          timeEstimate: "20 phút",
          checklist: [
            "Đọc log file từ script backup để xác nhận không có lỗi phát sinh",
            "Kiểm tra kích thước file backup (so sánh với trung bình các ngày trước)",
            "Tính toán checksum SHA256 của file backup vừa tạo",
            "Ghi nhận kết quả xác minh vào hệ thống log nội bộ",
          ],
        },
        {
          id: 4,
          title: "Đồng bộ hóa lên Cloud Storage",
          description:
            "Tải bản sao lưu lên bộ lưu trữ đám mây biệt lập vật lý để bảo vệ dữ liệu khỏi các sự cố cháy nổ hoặc mã độc ransomware cục bộ.",
          responsible: "Quản trị viên hệ thống",
          timeEstimate: "30 phút",
          checklist: [
            "Kích hoạt script đồng bộ lên Cloud Storage (AWS S3 Glacier)",
            "Thiết lập chính sách tự động xóa (Lifecycle Policy) bản backup cũ > 30 ngày trên Cloud",
            "Xác nhận tệp đã được tải lên thành công trên Cloud Console",
            "Bật chế độ khóa ghi (Object Lock) trên S3 chống xóa hoặc sửa đổi",
          ],
        },
        {
          id: 5,
          title: "Ghi nhật ký và báo cáo kết quả",
          description:
            "Gửi email báo cáo tình trạng sao lưu tự động cho Trưởng bộ phận IT và cập nhật trạng thái vào file theo dõi của phòng ban.",
          responsible: "Quản trị viên hệ thống",
          timeEstimate: "10 phút",
          checklist: [
            "Kiểm tra email thông báo tự động từ hệ thống giám sát backup",
            "Nếu backup lỗi, lập tức gửi cảnh báo mức độ Cao sang kênh Slack nội bộ",
            "Cập nhật trạng thái 'Thành công' hoặc 'Lỗi' vào bảng theo dõi Sheets",
            "Lên lịch test phục hồi dữ liệu (Restore Test) định kỳ mỗi tháng một lần",
          ],
        },
      ],
      risks: [
        "File backup bị hỏng không phục hồi được do lỗi ổ đĩa trong quá trình nén dữ liệu",
        "Backup thất bại do hết bộ nhớ đệm mà không có cảnh báo kịp thời",
        "Mã độc tấn công mã hóa luôn cả ổ đĩa backup nếu không cấu hình bảo mật tách biệt",
      ],
      references: [
        "Chính sách sao lưu và phục hồi thảm họa (Disaster Recovery Policy) v1.2",
        "Hướng dẫn cấu hình bảo mật AWS S3",
        "Script backup tự động hệ thống nguồn mở",
      ],
      version: "1.0",
      createdAt: new Date().toISOString(),
      status: "Draft" as const,
    };
  }

  // 5. Default Template: Order Error Handling
  return {
    title:
      input.rawDescription.length < 60
        ? input.rawDescription
        : "Quy trình xử lý đơn hàng bị lỗi",
    category: "Vận hành" as const,
    tags: ["đơn hàng", "xử lý lỗi", "khách hàng", "hoàn tiền"],
    department: input.department || "Vận hành & Kinh doanh",
    purpose:
      "Đảm bảo mọi đơn hàng bị lỗi được xử lý kịp thời, đồng nhất và đúng quy trình nhằm bảo vệ quyền lợi khách hàng và giảm thiểu tổn thất cho doanh nghiệp.",
    scope:
      "Áp dụng cho toàn bộ nhân viên phòng CSKH, bộ phận vận hành và nhân viên kho. Bao gồm tất cả đơn hàng phát sinh lỗi trong vòng 30 ngày kể từ ngày giao hàng.",
    owner: "Trưởng phòng Vận hành",
    reviewDate: new Date(Date.now() + 180 * 24 * 60 * 60 * 1000)
      .toISOString()
      .split("T")[0],
    steps: [
      {
        id: 1,
        title: "Tiếp nhận và ghi nhận khiếu nại",
        description:
          "Nhân viên CSKH tiếp nhận thông tin khiếu nại từ khách hàng qua điện thoại, email hoặc chat. Ghi nhận đầy đủ thông tin và tạo ticket trong hệ thống.",
        responsible: "Nhân viên CSKH",
        timeEstimate: "5-10 phút",
        checklist: [
          "Xác nhận mã đơn hàng với khách hàng",
          "Ghi rõ loại lỗi: hỏng, thiếu, sai sản phẩm",
          "Chụp ảnh/video minh chứng từ khách hàng",
          "Tạo ticket hỗ trợ trong hệ thống CRM",
          "Gửi email xác nhận đã nhận khiếu nại cho khách",
        ],
        notes: "Luôn duy trì thái độ chuyên nghiệp và cảm thông với khách hàng.",
      },
      {
        id: 2,
        title: "Xác minh và phân loại lỗi",
        description:
          "Kiểm tra hệ thống để xác minh thông tin đơn hàng, xác định nguyên nhân lỗi và phân loại mức độ ưu tiên xử lý.",
        responsible: "Nhân viên CSKH / Tổ trưởng",
        timeEstimate: "15-20 phút",
        checklist: [
          "Truy cập hệ thống kiểm tra lịch sử đơn hàng",
          "Xác minh tình trạng giao hàng với đơn vị vận chuyển",
          "Phân loại: Lỗi kho / Lỗi vận chuyển / Lỗi sản phẩm",
          "Đánh giá mức độ ưu tiên (Cao/Trung/Thấp)",
        ],
        notes:
          "Đơn hàng giá trị > 5 triệu VNĐ phải báo cáo ngay lên Tổ trưởng.",
      },
      {
        id: 3,
        title: "Phê duyệt phương án xử lý",
        description:
          "Tổ trưởng hoặc Quản lý xem xét và phê duyệt phương án xử lý phù hợp: giao lại hàng, hoàn tiền hoặc đổi hàng.",
        responsible: "Tổ trưởng CSKH",
        timeEstimate: "10-15 phút",
        checklist: [
          "Xem xét đề xuất từ nhân viên CSKH",
          "Quyết định phương án: giao lại / hoàn tiền / đổi hàng",
          "Phê duyệt trên hệ thống",
          "Thông báo quyết định cho nhân viên thực hiện",
        ],
      },
      {
        id: 4,
        title: "Thực hiện phương án đã phê duyệt",
        description:
          "Triển khai phương án xử lý đã được phê duyệt: xử lý hoàn tiền, tạo đơn giao lại, hoặc chuẩn bị hàng đổi.",
        responsible: "Nhân viên Kho / Kế toán / CSKH",
        timeEstimate: "30 phút - 1 ngày làm việc",
        checklist: [
          "Giao lại hàng: Tạo phiếu xuất kho mới, liên hệ đơn vị vận chuyển",
          "Hoàn tiền: Xử lý hoàn tiền qua cổng thanh toán trong 3-5 ngày",
          "Đổi hàng: Yêu cầu khách hoàn trả hàng lỗi trước khi giao mới",
          "Cập nhật trạng thái ticket trong hệ thống",
        ],
      },
      {
        id: 5,
        title: "Thông báo và xác nhận với khách hàng",
        description:
          "Liên hệ khách hàng thông báo tiến độ và kết quả xử lý. Xác nhận khách hàng hài lòng với phương án.",
        responsible: "Nhân viên CSKH",
        timeEstimate: "10 phút",
        checklist: [
          "Gọi điện / gửi email thông báo kết quả",
          "Cung cấp mã vận đơn mới (nếu giao lại)",
          "Xác nhận thời gian hoàn tiền (nếu hoàn)",
          "Hỏi mức độ hài lòng của khách hàng (1-5 sao)",
        ],
        notes:
          "Ghi lại điểm hài lòng của khách vào hệ thống để theo dõi chất lượng dịch vụ.",
      },
      {
        id: 6,
        title: "Đóng ticket và báo cáo",
        description:
          "Hoàn tất ticket, ghi nhận nguyên nhân gốc rễ và tổng hợp báo cáo định kỳ để cải thiện quy trình.",
        responsible: "Tổ trưởng CSKH",
        timeEstimate: "10 phút",
        checklist: [
          "Cập nhật trạng thái ticket sang 'Đã giải quyết'",
          "Ghi nhận nguyên nhân gốc rễ",
          "Thêm vào báo cáo tuần về đơn hàng lỗi",
          "Đề xuất cải tiến nếu lỗi tái diễn > 3 lần",
        ],
      },
    ],
    risks: [
      "Khách hàng không hài lòng với thời gian xử lý quá lâu (> 3 ngày làm việc)",
      "Hoàn tiền bị trì hoãn do lỗi cổng thanh toán hoặc thiếu thông tin tài khoản khách",
      "Hàng thay thế không còn trong kho gây khó khăn cho xử lý đổi hàng",
      "Nhân viên mới chưa nắm rõ quy trình xử lý lỗi đặc thù theo loại sản phẩm",
    ],
    references: [
      "Chính sách bảo hành và đổi trả sản phẩm v2.1",
      "Hệ thống CRM - Hướng dẫn tạo và quản lý ticket",
      "Quy trình hoàn tiền - Phòng kế toán",
      "Danh bạ liên hệ đơn vị vận chuyển",
    ],
    version: "1.0",
    createdAt: new Date().toISOString(),
    status: "Draft" as const,
  };
}
