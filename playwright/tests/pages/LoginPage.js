export class LoginPage {
  constructor(page) {
    this.page = page;
    this.username = page.locator('input[name="username"]');
    this.password = page.locator('input[name="password"]');
    this.logInButton = page.locator('input.button[value="Log In"]');
    this.accountsHeading = page.getByRole('heading', { name: 'Accounts Overview' });
  }

  async open() {
    await this.page.goto('index.htm');
  }

  async logIn(username, password) {
    await this.username.fill(username);
    await this.password.fill(password);
    await this.logInButton.click();
  }
}
