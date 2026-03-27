"""
generate_descriptions.py — InMacombIL AI Description Generator
Uses the Claude API to write warm, locally-flavored descriptions for businesses
that are missing them in businesses.json.

Requirements:
    pip install anthropic

Usage:
    python generate_descriptions.py --key YOUR_API_KEY
    python generate_descriptions.py --key YOUR_API_KEY --preview   (show without saving)
    python generate_descriptions.py --key YOUR_API_KEY --batch 10  (process 10 at a time)

Get your API key at: https://console.anthropic.com
"""

import json
import argparse
import time
import anthropic

SYSTEM_PROMPT = """You write short, warm, locally-flavored business descriptions for InMacombIL — 
a community business directory for Macomb, Illinois (pop. ~17,000, home of Western Illinois University).

Your descriptions should:
- Be EXACTLY 2 sentences
- Sound like a knowledgeable local wrote them, not a press release
- Be specific and descriptive — avoid generic filler like "quality products and services"
- Feel warm and community-focused
- NOT start every sentence the same way
- NOT mention "Macomb" in every description — it's implied
- Be under 220 characters total

You will receive business details and return ONLY a JSON array. No preamble, no markdown, no explanation."""

def generate_descriptions(businesses, client, batch_size=10, preview=False):
    # Find businesses missing descriptions
    needs_desc = [
        b for b in businesses 
        if not b.get('description') or len(b.get('description', '')) < 20
    ]
    
    print(f"\n📝 Businesses needing descriptions: {len(needs_desc)}")
    print(f"   Processing in batches of {batch_size}...")
    print(f"   {'PREVIEW MODE — not saving' if preview else 'Will save to businesses.json'}\n")

    # Build a lookup for quick updating
    biz_by_slug = {b['slug']: b for b in businesses}
    
    updated = 0
    errors = []
    
    # Process in batches
    for i in range(0, len(needs_desc), batch_size):
        batch = needs_desc[i:i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (len(needs_desc) + batch_size - 1) // batch_size
        
        print(f"Batch {batch_num}/{total_batches} — processing {len(batch)} businesses...")
        
        # Build prompt for this batch
        biz_list = "\n".join([
            f"- {b['name']} | {b['category']} | {b.get('address', 'Macomb, IL')} | Hours: {b.get('hours', 'unknown')} | Website: {'yes' if b.get('website') else 'no'}"
            for b in batch
        ])
        
        user_prompt = f"""Write 2-sentence descriptions for these Macomb, IL businesses.
Return ONLY a JSON array like:
[{{"slug": "business-slug", "description": "Two sentence description."}}, ...]

Businesses:
{biz_list}

Slugs (in same order):
{json.dumps([b['slug'] for b in batch])}"""

        try:
            message = client.messages.create(
                model="claude-opus-4-6",
                max_tokens=1500,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}]
            )
            
            raw = message.content[0].text.strip()
            
            # Clean markdown if present
            if raw.startswith('```'):
                raw = raw.split('```')[1]
                if raw.startswith('json'):
                    raw = raw[4:]
            raw = raw.strip()
            
            results = json.loads(raw)
            
            for item in results:
                slug = item.get('slug')
                desc = item.get('description', '').strip()
                
                if not slug or not desc:
                    continue
                    
                if preview:
                    # Find name for display
                    name = next((b['name'] for b in batch if b['slug'] == slug), slug)
                    print(f"\n  📍 {name}")
                    print(f"     {desc}")
                else:
                    if slug in biz_by_slug:
                        biz_by_slug[slug]['description'] = desc
                        updated += 1
                        name = biz_by_slug[slug]['name']
                        print(f"  ✅ {name}")
            
            # Be respectful to the API — small pause between batches
            if i + batch_size < len(needs_desc):
                time.sleep(1)
                
        except json.JSONDecodeError as e:
            print(f"  ⚠️  JSON parse error in batch {batch_num}: {e}")
            print(f"     Raw response: {raw[:200]}...")
            errors.append(f"Batch {batch_num}: JSON parse error")
        except Exception as e:
            print(f"  ❌ Error in batch {batch_num}: {e}")
            errors.append(f"Batch {batch_num}: {str(e)}")
    
    return updated, errors

def main():
    parser = argparse.ArgumentParser(description='Generate business descriptions using Claude AI')
    parser.add_argument('--key',     required=True, help='Anthropic API key')
    parser.add_argument('--json',    default='businesses.json', help='Path to businesses.json')
    parser.add_argument('--preview', action='store_true', help='Preview only, do not save')
    parser.add_argument('--batch',   type=int, default=10, help='Businesses per API call (default: 10)')
    args = parser.parse_args()

    # Load businesses
    with open(args.json) as f:
        businesses = json.load(f)

    print(f"🏪 Loaded {len(businesses)} businesses from {args.json}")

    # Init client
    client = anthropic.Anthropic(api_key=args.key)

    # Run generator
    updated, errors = generate_descriptions(
        businesses,
        client,
        batch_size=args.batch,
        preview=args.preview
    )

    # Save if not preview
    if not args.preview and updated > 0:
        # Backup first
        backup_path = args.json.replace('.json', '_backup.json')
        with open(backup_path, 'w') as f:
            json.dump(businesses, f, indent=2, ensure_ascii=False)
        print(f"\n💾 Backup saved to {backup_path}")

        # Save updated file
        with open(args.json, 'w') as f:
            json.dump(businesses, f, indent=2, ensure_ascii=False)
        print(f"✅ Saved {updated} new descriptions to {args.json}")

    # Summary
    print(f"\n{'='*50}")
    print(f"COMPLETE")
    print(f"  Updated:  {updated} descriptions")
    print(f"  Errors:   {len(errors)}")
    if errors:
        for e in errors:
            print(f"    - {e}")

    if not args.preview:
        print(f"\nNext steps:")
        print(f"  1. Review the descriptions in businesses.json")
        print(f"  2. Run: python generate_profiles.py")
        print(f"  3. Upload updated businesses folder to Netlify")

if __name__ == '__main__':
    main()
