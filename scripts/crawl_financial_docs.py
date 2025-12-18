"""
Vietnamese Financial Document Crawler
Downloads PDF, Word, Excel files from public Vietnamese financial sources.

Usage:
    # Recommended: use curated list (stable, verified URLs)
    python scripts/crawl_financial_docs.py --sample-only --output knowledge/financial_docs

    # Or: crawl index pages (meInvoice) + curated list
    python scripts/crawl_financial_docs.py --output knowledge/financial_docs
"""

import os
import sys
import logging
import asyncio
import aiohttp
import aiofiles
from pathlib import Path
from typing import List, Dict, Set
from urllib.parse import urljoin, urlparse
from dataclasses import dataclass
from datetime import datetime
import re
import hashlib

sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class DocumentSource:
    """Configuration for a document source (index page + extensions to extract)."""
    name: str
    base_url: str
    search_patterns: List[str]
    file_extensions: List[str]
    headers: Dict[str, str] = None


# Public, no-auth index sources (safe to crawl)
SOURCES: List[DocumentSource] = [
    DocumentSource(
        name="MISA meInvoice - Phieu Chi Templates",
        base_url="https://www.meinvoice.vn",
        search_patterns=[
            "/tin-tuc/25863/tai-mau-phieu-chi/",
        ],
        file_extensions=[".pdf", ".doc", ".docx", ".xls", ".xlsx"],
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        },
    ),
]


class FinancialDocCrawler:
    """
    Async crawler for Vietnamese financial documents from curated, public sources.
    """

    def __init__(
        self,
        output_dir: str,
        max_concurrent: int = 5,
        max_retries: int = 3,
        timeout: int = 30,
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.max_concurrent = max_concurrent
        self.max_retries = max_retries
        self.timeout = aiohttp.ClientTimeout(total=timeout)

        self.downloaded_hashes: Set[str] = set()
        self.stats = {
            "total_found": 0,
            "downloaded": 0,
            "skipped": 0,
            "failed": 0,
        }

    async def crawl_all_sources(self) -> Dict:
        """Crawl all configured index sources."""
        if not SOURCES:
            logger.warning("No SOURCES configured.")
            return self.stats

        logger.info(f"Starting crawl to {self.output_dir}")

        async with aiohttp.ClientSession(timeout=self.timeout) as session:
            for source in SOURCES:
                await self._crawl_source(session, source)

        logger.info(f"Crawl complete: {self.stats}")
        return self.stats

    async def _crawl_source(self, session: aiohttp.ClientSession, source: DocumentSource):
        """Crawl a single source index page."""
        logger.info(f"Crawling {source.name}...")

        doc_urls = await self._find_documents(session, source)
        self.stats["total_found"] += len(doc_urls)

        if not doc_urls:
            logger.info(f"No documents found for {source.name}")
            return

        semaphore = asyncio.Semaphore(self.max_concurrent)
        tasks = [
            self._download_with_semaphore(session, url, source, semaphore)
            for url in doc_urls
        ]

        await asyncio.gather(*tasks, return_exceptions=True)

    async def _find_documents(
        self,
        session: aiohttp.ClientSession,
        source: DocumentSource,
    ) -> List[str]:
        """Find document URLs from index pages."""
        doc_urls: List[str] = []

        for pattern in source.search_patterns:
            url = urljoin(source.base_url, pattern)
            try:
                async with session.get(url, headers=source.headers) as resp:
                    if resp.status == 200:
                        html = await resp.text()
                        urls = self._extract_doc_urls(html, source)
                        doc_urls.extend(urls)
                        logger.info(f"Found {len(urls)} document links on {url}")
                    else:
                        logger.warning(f"Failed to fetch {url}: HTTP {resp.status}")
            except Exception as e:
                logger.warning(f"Failed to fetch {url}: {e}")

        return list(set(doc_urls))

    def _extract_doc_urls(self, html: str, source: DocumentSource) -> List[str]:
        """Extract document URLs from HTML."""
        urls: List[str] = []

        href_pattern = r'href=["\']([^"\']+)["\']'
        matches = re.findall(href_pattern, html, re.IGNORECASE)

        for match in matches:
            lower = match.lower()
            for ext in source.file_extensions:
                if lower.endswith(ext):
                    full_url = urljoin(source.base_url, match)
                    urls.append(full_url)
                    break

        return urls

    async def _download_with_semaphore(
        self,
        session: aiohttp.ClientSession,
        url: str,
        source: DocumentSource,
        semaphore: asyncio.Semaphore,
    ):
        """Download with semaphore for rate limiting."""
        async with semaphore:
            await self._download_file(session, url, source)

    async def _download_file(
        self,
        session: aiohttp.ClientSession,
        url: str,
        source: DocumentSource,
    ):
        """Download a single file with retries."""
        for attempt in range(self.max_retries):
            try:
                async with session.get(url, headers=source.headers) as resp:
                    if resp.status != 200:
                        logger.warning(f"Failed to download {url}: HTTP {resp.status}")
                        continue

                    content = await resp.read()

                    content_hash = hashlib.md5(content).hexdigest()
                    if content_hash in self.downloaded_hashes:
                        logger.debug(f"Skipping duplicate: {url}")
                        self.stats["skipped"] += 1
                        return

                    self.downloaded_hashes.add(content_hash)

                    filename = self._generate_filename(url, source)
                    filepath = self.output_dir / filename

                    async with aiofiles.open(filepath, "wb") as f:
                        await f.write(content)

                    logger.info(f"Downloaded: {filename} ({len(content)} bytes)")
                    self.stats["downloaded"] += 1
                    return

            except asyncio.TimeoutError:
                logger.warning(f"Timeout downloading {url} (attempt {attempt + 1})")
            except Exception as e:
                logger.warning(f"Error downloading {url}: {e} (attempt {attempt + 1})")

        self.stats["failed"] += 1

    def _generate_filename(self, url: str, source: DocumentSource) -> str:
        """Generate safe filename from URL."""
        parsed = urlparse(url)
        original_name = Path(parsed.path).name

        safe_name = re.sub(r"[^\w\-_\.]", "_", original_name)
        prefix = source.name.lower().replace(" ", "_").replace("-", "_")[:20]

        final_name = f"{prefix}_{safe_name}"
        if (self.output_dir / final_name).exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            name, ext = os.path.splitext(safe_name)
            final_name = f"{prefix}_{name}_{timestamp}{ext}"

        return final_name


# Curated public documents (verified direct download URLs)
CURATED_DOCS = [
    # ========== VIETNAMESE SOURCES ==========
    
    # --- Tax guidance / Thuế ---
    {
        "url": "https://www.pwc.com/vn/vn/publications/2024/ptb-2024.pdf",
        "filename": "pwc_so_tay_thue_viet_nam_2024_vi.pdf",
        "description": "PwC – Sổ tay thuế Việt Nam 2024 (tiếng Việt)",
    },
    {
        "url": "https://www.pwc.com/vn/en/publications/2024/ptb-2024.pdf",
        "filename": "pwc_vietnam_tax_booklet_2024_en.pdf",
        "description": "PwC – Vietnam Pocket Tax Book 2024 (English)",
    },
    {
        "url": "https://vn.andersen.com/wp-content/uploads/2025/03/Andersen-in-Vietnam-Tax-Booklet_2025.pdf",
        "filename": "andersen_vietnam_tax_booklet_2025.pdf",
        "description": "Andersen – Vietnam Tax Booklet 2025",
    },
    {
        "url": "https://vn.andersen.com/wp-content/uploads/2024/09/Andersen-in-Vietnam-Vietnam-Tax-Booklet-2024.pdf",
        "filename": "andersen_vietnam_tax_booklet_2024.pdf",
        "description": "Andersen – Vietnam Tax Booklet 2024",
    },
    {
        "url": (
            "https://cdn.thuvienphapluat.vn/uploads/tintuc/2025/05/13/"
            "3.%20C%C3%A1%20nh%C3%A2n%2C%20h%E1%BB%99%20kinh%20doanh_compressed.pdf"
        ),
        "filename": "gdt_huong_dan_thue_ca_nhan_ho_kinh_doanh_tmdt.pdf",
        "description": "GDT – Hướng dẫn nghĩa vụ thuế cá nhân, hộ kinh doanh TMĐT",
    },
    {
        "url": (
            "https://gdt.gov.vn/wps/wcm/connect/87397612-7c23-438c-be6d-3b00cbe302dd/"
            "HDSD_HTKK3.1.4_Cung_cap_cho_DN.pdf?MOD=AJPERES&"
            "CACHEID=87397612-7c23-438c-be6d-3b00cbe302dd"
        ),
        "filename": "gdt_huong_dan_su_dung_htkk.pdf",
        "description": "GDT – Hướng dẫn sử dụng ứng dụng HTKK",
    },
    # Budgeting / financial planning
    {
        "url": "https://files.consumerfinance.gov/f/documents/cfpb_my_new_money_goal_vi.pdf",
        "filename": "cfpb_lap_ke_hoach_tai_chinh_muc_tieu.pdf",
        "description": "CFPB – Bảng lập mục tiêu tiền bạc mới (tiếng Việt)",
    },
    # Insurance education
    {
        "url": "https://www.consumer-action.org/downloads/vietnamese/Individual_Health_Insurance_2019_VN.pdf",
        "filename": "consumer_action_huong_dan_bao_hiem_suc_khoe.pdf",
        "description": "Consumer Action – Hướng dẫn bảo hiểm cá nhân (tiếng Việt)",
    },
    # Accounting templates - Thông tư 200
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-200.doc",
        "filename": "meinvoice_phieu_chi_tt200.doc",
        "description": "Mẫu phiếu chi theo Thông tư 200 (Word)",
    },
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/mau_phieu_chi_TT_200.xls",
        "filename": "meinvoice_phieu_chi_tt200.xls",
        "description": "Mẫu phiếu chi theo Thông tư 200 (Excel)",
    },
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-200.pdf",
        "filename": "meinvoice_phieu_chi_tt200.pdf",
        "description": "Mẫu phiếu chi theo Thông tư 200 (PDF)",
    },
    # Thông tư 133
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-133.doc",
        "filename": "meinvoice_phieu_chi_tt133.doc",
        "description": "Mẫu phiếu chi theo Thông tư 133 (Word)",
    },
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau_phieu_chi_TT_133.xlsx",
        "filename": "meinvoice_phieu_chi_tt133.xlsx",
        "description": "Mẫu phiếu chi theo Thông tư 133 (Excel)",
    },
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-133.pdf",
        "filename": "meinvoice_phieu_chi_tt133.pdf",
        "description": "Mẫu phiếu chi theo Thông tư 133 (PDF)",
    },
    # Thông tư 88 (hộ kinh doanh)
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/mau-phieu-chi-theo-thong-tu-88.doc",
        "filename": "meinvoice_phieu_chi_tt88.doc",
        "description": "Mẫu phiếu chi theo Thông tư 88 (Word)",
    },
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/mau-phieu-chi-theo-thong-tu-88-1.pdf",
        "filename": "meinvoice_phieu_chi_tt88.pdf",
        "description": "Mẫu phiếu chi theo Thông tư 88 (PDF)",
    },
    # Thông tư 79
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-79.doc",
        "filename": "meinvoice_phieu_chi_tt79.doc",
        "description": "Mẫu phiếu chi theo Thông tư 79 (Word)",
    },
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-79.pdf",
        "filename": "meinvoice_phieu_chi_tt79.pdf",
        "description": "Mẫu phiếu chi theo Thông tư 79 (PDF)",
    },
    # Thông tư 107
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-107.doc",
        "filename": "meinvoice_phieu_chi_tt107.doc",
        "description": "Mẫu phiếu chi theo Thông tư 107 (Word)",
    },
    {
        "url": "https://www.meinvoice.vn/wp-content/uploads/2024/10/Mau-Phieu-chi-theo-Thong-tu-107.pdf",
        "filename": "meinvoice_phieu_chi_tt107.pdf",
        "description": "Mẫu phiếu chi theo Thông tư 107 (PDF)",
    },
    
    # --- Vietnam Investment & Business Guides ---
    {
        "url": "https://assets.kpmg.com/content/dam/kpmg/vn/pdf/publication/2021/official-vietnam-investment-handbook-2021-kpmg-vnip-lite.pdf",
        "filename": "kpmg_vietnam_investment_handbook_2021.pdf",
        "description": "KPMG – Vietnam Investment Handbook 2021",
    },

    {
        "url": "https://vntr.moit.gov.vn/storage/publications/publications/12-an-introduction-to-doing-business-in-vietnam-2022-1.pdf",
        "filename": "moit_doing_business_vietnam_2022.pdf",
        "description": "MOIT – Introduction to Doing Business in Vietnam 2022",
    },
    {
        "url": "https://wtocenter.vn/file/18820/the-e-book-on-east-asia-investment-practice--vietnam.pdf",
        "filename": "wtocenter_east_asia_investment_vietnam.pdf",
        "description": "WTO Center – East Asia Investment Practice: Vietnam",
    },
    
    # --- Vietnam Financial Reports (World Bank) ---
    {
        "url": "https://documents1.worldbank.org/curated/en/289761626236296109/pdf/Vietnam-Government-Finance-Statistics-Manual.pdf",
        "filename": "worldbank_vietnam_govt_finance_statistics.pdf",
        "description": "World Bank – Vietnam Government Finance Statistics Manual",
    },
    {
        "url": "https://documents1.worldbank.org/curated/en/099092923114539690/pdf/BOSIB0296fed340a7092a708ff1846e7b87.pdf",
        "filename": "worldbank_vietnam_economic_report_2023.pdf",
        "description": "World Bank – Vietnam Economic Report 2023",
    },
    
    # --- Vietnam Financial Literacy & Fintech ---
    {
        "url": "https://www.homecredit.vn/upload/Ebook_Now_you_know_Eng_compressed_e09cf4ac94.pdf",
        "filename": "homecredit_vietnam_financial_literacy_ebook.pdf",
        "description": "Home Credit Vietnam – Financial Literacy Ebook",
    },
    {
        "url": "https://www.ey.com/content/dam/ey-unified-site/ey-com/en-vn/campaigns/transparency-reports/documents/ey-vietnam-improving-vietnam-financial-inclusion-and-fintech-role-in-credit-institutions.pdf",
        "filename": "ey_vietnam_financial_inclusion_fintech.pdf",
        "description": "EY – Vietnam Financial Inclusion & Fintech",
    },
    {
        "url": "https://www.sbfnetwork.org/sites/default/files/2025/Apr/2021_Country_Progress_Report_Vietnam.pdf",
        "filename": "sbf_vietnam_sustainable_banking_2021.pdf",
        "description": "SBF Network – Vietnam Sustainable Banking Report 2021",
    },
    
    # ========== ENGLISH/INTERNATIONAL SOURCES ==========
    
    # --- OECD Financial Education ---
    {
        "url": "https://www.oecd.org/content/dam/oecd/en/publications/reports/2023/12/oecd-infe-2023-international-survey-of-adult-financial-literacy_8ce94e2c/56003a32-en.pdf",
        "filename": "oecd_adult_financial_literacy_survey_2023.pdf",
        "description": "OECD – International Survey of Adult Financial Literacy 2023",
    },
    {
        "url": "https://www.oecd.org/content/dam/oecd/en/publications/reports/2020/06/oecd-infe-2020-international-survey-of-adult-financial-literacy_bbad9b27/145f5607-en.pdf",
        "filename": "oecd_adult_financial_literacy_survey_2020.pdf",
        "description": "OECD – International Survey of Adult Financial Literacy 2020",
    },
    {
        "url": "https://www.oecd.org/content/dam/oecd/en/publications/reports/2017/03/financial-education-for-micro-small-and-medium-sized-enterprises-in-asia_12d10983/ae220397-en.pdf",
        "filename": "oecd_financial_education_msme_asia.pdf",
        "description": "OECD – Financial Education for MSMEs in Asia",
    },
    {
        "url": "https://www.oecd.org/content/dam/oecd/en/publications/reports/2019/08/transition-finance-country-study-viet-nam_85269e24/3cb86a6c-en.pdf",
        "filename": "oecd_transition_finance_vietnam.pdf",
        "description": "OECD – Transition Finance Country Study: Vietnam",
    },
    {
        "url": "https://www.oecd.org/content/dam/oecd/en/publications/reports/2021/10/g20-oecd-report-on-financial-consumer-protection-and-financial-inclusion-in-the-context-of-covid-19_54650fe4/9add0870-en.pdf",
        "filename": "oecd_g20_financial_consumer_protection_covid19.pdf",
        "description": "G20/OECD – Financial Consumer Protection During COVID-19",
    },
    
    # --- US Government Financial Literacy ---
    {
        "url": "https://mycreditunion.gov/sites/default/static-files/money-basics-guide-budgeting-savings.pdf",
        "filename": "ncua_money_basics_budgeting_savings.pdf",
        "description": "NCUA – Money Basics: Budgeting & Savings Guide",
    },
    
    # --- BIS Investment Education ---
    {
        "url": "https://www.bis.org/publ/bppdf/bispap123.pdf",
        "filename": "bis_financial_literacy_asia_pacific.pdf",
        "description": "BIS – Financial Literacy in Asia Pacific",
    },
]


async def download_curated_docs(output_dir: str):
    """Download curated Vietnamese financial documents (verified URLs)."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    logger.info(f"Downloading {len(CURATED_DOCS)} curated documents to {output_dir}")

    timeout = aiohttp.ClientTimeout(total=60)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }

    success_count = 0
    fail_count = 0

    async with aiohttp.ClientSession(timeout=timeout) as session:
        for doc in CURATED_DOCS:
            try:
                async with session.get(doc["url"], headers=headers) as resp:
                    if resp.status == 200:
                        content = await resp.read()
                        filepath = output_path / doc["filename"]
                        async with aiofiles.open(filepath, "wb") as f:
                            await f.write(content)
                        logger.info(f"✅ Downloaded: {doc['filename']} ({len(content)} bytes)")
                        success_count += 1
                    else:
                        logger.warning(f"❌ Failed: {doc['filename']} (HTTP {resp.status})")
                        fail_count += 1
            except Exception as e:
                logger.warning(f"❌ Error: {doc['filename']} - {e}")
                fail_count += 1

    logger.info(f"Download complete: {success_count} success, {fail_count} failed")


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Download Vietnamese financial documents (public, no-auth)"
    )
    parser.add_argument(
        "--output", "-o",
        default="knowledge/financial_docs",
        help="Output directory for downloaded files",
    )
    parser.add_argument(
        "--sample-only",
        action="store_true",
        help="Only download curated documents (recommended, most reliable)",
    )
    parser.add_argument(
        "--max-concurrent", "-c",
        type=int,
        default=3,
        help="Maximum concurrent downloads",
    )

    args = parser.parse_args()

    project_root = Path(__file__).parent.parent
    output_dir = project_root / args.output

    if args.sample_only:
        asyncio.run(download_curated_docs(str(output_dir)))
    else:
        crawler = FinancialDocCrawler(
            output_dir=str(output_dir),
            max_concurrent=args.max_concurrent,
        )
        asyncio.run(crawler.crawl_all_sources())
        asyncio.run(download_curated_docs(str(output_dir)))

    print(f"\n📁 Files saved to: {output_dir}")
    
    all_files = list(output_dir.glob("*"))
    real_docs = [f for f in all_files if f.suffix.lower() in ['.pdf', '.doc', '.docx', '.xls', '.xlsx']]
    print(f"📊 Total real documents: {len(real_docs)}")
    
    for f in real_docs:
        size_kb = f.stat().st_size / 1024
        print(f"   - {f.name} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
