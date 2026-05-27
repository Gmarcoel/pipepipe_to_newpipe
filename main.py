import argparse
import sys

from tools.zip_converter import convert_zip


def main() -> None:
    parser = argparse.ArgumentParser(description='Convert PipePipe export to NewPipe format')
    parser.add_argument('input', help='PipePipe .zip export file')
    parser.add_argument('output', help='Output .zip file path')
    args = parser.parse_args()

    try:
        convert_zip(args.input, args.output)
        print(f'Written: {args.output}')
    except Exception as e:
        print(f'Error: {e}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
